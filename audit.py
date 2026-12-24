import asyncio
import logging
import os

import certifi
import psycopg

KEEP_DAYS = 90
TIMEOUT = 5
log = logging.getLogger("uvicorn.error")


async def record(
    user: dict, event: str, larp: str | None = None, live: bool | None = None,
    model: str | None = None, seconds: float | None = None,
) -> None:
    """Never raises: if the database is down, the event is lost and the app carries on."""
    who = {k: user[k] for k in ("user", "email", "name")}
    try:
        async with asyncio.timeout(TIMEOUT):
            # Neon's pooler can hand each statement a different connection, which breaks prepared statements.
            async with await psycopg.AsyncConnection.connect(
                os.environ["DATABASE_URL"], sslrootcert=certifi.where(), prepare_threshold=None
            ) as db:
                # Update first: an upsert would use up a new id on every visit.
                found = await db.execute(
                    "UPDATE users SET email = %(email)s, name = %(name)s "
                    "WHERE source = 'google' AND source_id = %(user)s RETURNING id",
                    who,
                )
                row = await found.fetchone()
                if not row:
                    added = await db.execute(
                        "INSERT INTO users (source, source_id, email, name) "
                        "VALUES ('google', %(user)s, %(email)s, %(name)s) "
                        "ON CONFLICT (source, source_id) DO UPDATE SET email = %(email)s RETURNING id",
                        who,
                    )
                    row = await added.fetchone()
                await db.execute(
                    "INSERT INTO events (user_id, event, larp, live, model, seconds) VALUES (%s, %s, %s, %s, %s, %s)",
                    (row[0], event, larp, live, model, seconds),
                )
                if event == "sign_in":
                    await db.execute(
                        "DELETE FROM users WHERE NOT EXISTS (SELECT FROM events "
                        "WHERE user_id = users.id AND at > now() - make_interval(days => %s))",
                        (KEEP_DAYS,),
                    )
    except (psycopg.Error, OSError, TimeoutError) as e:
        log.error("audit write failed: %s %s", event, type(e).__name__)
