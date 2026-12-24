import asyncio
import logging
import os
from contextlib import asynccontextmanager

import certifi
import psycopg

KEEP_DAYS = 90
TIMEOUT = 8
FIRST_DAY_LARPS = 10
RETURN_DAY_LARPS = 3
TOTAL_DAILY = int(os.getenv("TOTAL_DAILY", "200"))
DOWN = (psycopg.Error, OSError, TimeoutError)
log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def database():
    async with asyncio.timeout(TIMEOUT):
        # Neon's pooler can hand each statement a different connection, which breaks prepared statements.
        async with await psycopg.AsyncConnection.connect(
            os.environ["DATABASE_URL"], sslrootcert=certifi.where(), prepare_threshold=None
        ) as db:
            yield db


async def save(db, user: dict, event: str, larp=None, live=None, model=None, seconds=None) -> int:
    """Return the user's id, adding them if they are new."""
    who = {k: user[k] for k in ("user", "email", "name")}
    # Update first: an upsert would use up a new id on every visit.
    found = await db.execute(
        "UPDATE users SET email = %(email)s, name = %(name)s "
        "WHERE source = 'google' AND source_id = %(user)s RETURNING id",
        who,
    )
    row = await found.fetchone()
    if not row:
        added = await db.execute(
            "INSERT INTO users (source, source_id, email, name) VALUES ('google', %(user)s, %(email)s, %(name)s) "
            "ON CONFLICT (source, source_id) DO UPDATE SET email = %(email)s RETURNING id",
            who,
        )
        row = await added.fetchone()
    await db.execute(
        "INSERT INTO events (user_id, event, larp, live, model, seconds) VALUES (%s, %s, %s, %s, %s, %s)",
        (row[0], event, larp, live, model, seconds),
    )
    return row[0]


async def record(
    user: dict, event: str, larp: str | None = None, live: bool | None = None,
    model: str | None = None, seconds: float | None = None,
) -> None:
    """Never raises: if the database is down, the event is lost and the app carries on."""
    try:
        async with database() as db:
            await save(db, user, event, larp, live, model, seconds)
            if event == "sign_in":
                await db.execute(
                    "DELETE FROM users WHERE NOT EXISTS (SELECT FROM events "
                    "WHERE user_id = users.id AND at > now() - make_interval(days => %s))",
                    (KEEP_DAYS,),
                )
    except DOWN as e:
        log.error("audit write failed: %s %s", event, type(e).__name__)


async def reserve(user: dict, larp: str, model: str) -> str | None:
    """Take one larp from the user's allowance. Return who has run out, "user" or "everyone", or None if it was taken.

    Raises one of DOWN if the database can't be reached.
    """
    async with database() as db:
        # ponytail: one lock for everyone, so parallel requests can't overspend. Lock per user if this gets slow.
        await db.execute("SELECT pg_advisory_xact_lock(1)")
        user_id = await save(db, user, "larp_started", larp, True, model)
        counts = await db.execute(
            """
            SELECT count(*) FILTER (WHERE event = 'larp_started' AND live AND at >= today),
                count(*) FILTER (WHERE event = 'larp_started' AND live AND user_id = %(id)s)
                    - count(*) FILTER (WHERE event = 'larp_failed' AND live AND user_id = %(id)s),
                count(DISTINCT (at AT TIME ZONE 'UTC')::date) FILTER (WHERE user_id = %(id)s AND at < today)
            FROM events, (SELECT date_trunc('day', now(), 'UTC') AS today)
            """,
            {"id": user_id},
        )
        started_today, used, earlier_days = await counts.fetchone()
        out = None
        if started_today > TOTAL_DAILY:
            out = "everyone"
        elif used > FIRST_DAY_LARPS + RETURN_DAY_LARPS * earlier_days:
            out = "user"
        if out:
            await db.rollback()
        return out
