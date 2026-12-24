import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

import certifi
import psycopg

from larpcam import config
from larpcam.domain.allowance import Event, Kind
from larpcam.domain.user import User
from larpcam.service_layer.ports import StorageDown, UnknownUser

TIMEOUT = 8


class PostgresUsers:
    def __init__(self, db: psycopg.AsyncConnection):
        self.db = db

    async def add(self, user: User) -> None:
        values = {"source": user.source, "source_id": user.source_id, "email": user.email, "name": user.name}
        # Update first: an upsert would use up a new id on every sign-in.
        found = await self.db.execute(
            "UPDATE users SET email = %(email)s, name = %(name)s "
            "WHERE source = %(source)s AND source_id = %(source_id)s RETURNING id",
            values,
        )
        row = await found.fetchone()
        if not row:
            added = await self.db.execute(
                "INSERT INTO users (source, source_id, email, name) "
                "VALUES (%(source)s, %(source_id)s, %(email)s, %(name)s) "
                "ON CONFLICT (source, source_id) DO UPDATE SET email = %(email)s, name = %(name)s RETURNING id",
                values,
            )
            row = await added.fetchone()
        user.id = row[0]

    async def remove_inactive(self, since: datetime) -> None:
        await self.db.execute(
            "DELETE FROM users WHERE NOT EXISTS (SELECT FROM events WHERE user_id = users.id AND at > %s)", (since,)
        )


class PostgresEvents:
    def __init__(self, db: psycopg.AsyncConnection):
        self.db = db

    async def add(self, event: Event) -> None:
        try:
            await self.db.execute(
                "INSERT INTO events (user_id, event, at, larp, live, model, seconds) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (event.user_id, event.kind.value, event.at, event.larp, event.live, event.model, event.seconds),
            )
        except psycopg.errors.ForeignKeyViolation as e:
            raise UnknownUser from e

    async def list(self, user_id: int) -> list[Event]:
        rows = await self.db.execute(
            "SELECT user_id, event, at, larp, live, model, seconds FROM events WHERE user_id = %s ORDER BY at", (user_id,)
        )
        return [Event(user, Kind(kind), *rest) for user, kind, *rest in await rows.fetchall()]

    async def count_live_starts(self, since: datetime) -> int:
        rows = await self.db.execute(
            "SELECT count(*) FROM events WHERE event = %s AND live AND at >= %s", (Kind.STARTED.value, since)
        )
        return (await rows.fetchone())[0]


class PostgresUnitOfWork:
    def __init__(self, db: psycopg.AsyncConnection):
        self.db = db
        self.users = PostgresUsers(db)
        self.events = PostgresEvents(db)

    async def lock(self) -> None:
        await self.db.execute("SELECT pg_advisory_xact_lock(1)")

    async def commit(self) -> None:
        await self.db.commit()


@asynccontextmanager
async def storage():
    try:
        async with asyncio.timeout(TIMEOUT):
            # Neon's pooler can hand each statement a different connection, which breaks prepared statements.
            db = await psycopg.AsyncConnection.connect(
                config.DATABASE_URL, sslrootcert=certifi.where(), prepare_threshold=None
            )
            try:
                yield PostgresUnitOfWork(db)
            finally:
                # Closing without a commit rolls back.
                await db.close()
    except (psycopg.Error, OSError, TimeoutError) as e:
        raise StorageDown(type(e).__name__) from e
