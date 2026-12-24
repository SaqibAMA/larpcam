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
                await db.execute(
                    "INSERT INTO users (id, email, name) VALUES (%(user)s, %(email)s, %(name)s) "
                    "ON CONFLICT (id) DO UPDATE SET email = %(email)s, name = %(name)s, last_seen = now()",
                    who,
                )
                await db.execute(
                    "INSERT INTO events (user_id, event, larp, live, model, seconds) VALUES (%s, %s, %s, %s, %s, %s)",
                    (who["user"], event, larp, live, model, seconds),
                )
                if event == "sign_in":
                    await db.execute(
                        "DELETE FROM users WHERE last_seen < now() - make_interval(days => %s)", (KEEP_DAYS,)
                    )
    except (psycopg.Error, OSError, TimeoutError) as e:
        log.error("audit write failed: %s %s", event, type(e).__name__)
