import asyncio
import logging
import os

import certifi
import psycopg

KEEP_DAYS = 90
TIMEOUT = 5
log = logging.getLogger("uvicorn.error")


async def record(user: dict, event: str, larp: str | None = None, live: bool | None = None) -> None:
    """Never raises: if the database is down, the event is lost and the app carries on."""
    try:
        async with asyncio.timeout(TIMEOUT):
            # Neon's pooler can hand each statement a different connection, which breaks prepared statements.
            async with await psycopg.AsyncConnection.connect(
                os.environ["DATABASE_URL"], sslrootcert=certifi.where(), prepare_threshold=None, autocommit=True
            ) as db:
                await db.execute(
                    "INSERT INTO audit (event, user_id, name, email, larp, live) VALUES (%s, %s, %s, %s, %s, %s)",
                    (event, user["user"], user["name"], user["email"], larp, live),
                )
                if event == "sign_in":
                    await db.execute("DELETE FROM audit WHERE at < now() - make_interval(days => %s)", (KEEP_DAYS,))
    except (psycopg.Error, OSError, TimeoutError) as e:
        log.error("audit write failed: %s %s", event, type(e).__name__)
