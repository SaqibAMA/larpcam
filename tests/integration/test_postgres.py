import asyncio
import os
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from larpcam.adapters.postgres import storage
from larpcam.domain.allowance import Event, Kind
from larpcam.domain.exceptions import OutOfLarps
from larpcam.service_layer import services
from larpcam.service_layer.ports import StorageDown, UnknownUser
from tests.fakes import FakeImages, photo

URL = os.getenv("TEST_DATABASE_URL")
needs_postgres = pytest.mark.skipif(not URL, reason="needs TEST_DATABASE_URL, a disposable Postgres with schema.sql applied")
NOW = datetime.now(UTC)


@pytest.fixture
def owner():
    with psycopg.connect(URL, user="owner", autocommit=True) as db:
        db.execute("TRUNCATE users RESTART IDENTITY CASCADE")
        yield db


def sign_in(who="ann", email="ann@example.com"):
    return asyncio.run(services.sign_in("google", who, email, "'); DROP TABLE users;--", storage))


@needs_postgres
def test_users_keep_their_id_and_ids_have_no_gaps(owner):
    assert [sign_in(), sign_in(), sign_in(email="new@example.com"), sign_in("bo")] == [1, 1, 1, 2]
    assert owner.execute("SELECT email FROM users WHERE id = 1").fetchone() == ("new@example.com",)


@needs_postgres
def test_events_round_trip_and_roll_back_without_a_commit(owner):
    event = Event(sign_in(), Kind.MADE, NOW, "speaker", True, "m", 1.5)

    async def go(commit):
        async with storage() as uow:
            await uow.events.add(event)
            if commit:
                await uow.commit()
        async with storage() as uow:
            return await uow.events.list(event.user_id)

    assert event not in asyncio.run(go(commit=False))
    assert event in asyncio.run(go(commit=True))


@needs_postgres
def test_parallel_requests_cannot_overspend(owner):
    ann, images = sign_in(), FakeImages()

    async def go():
        tries = [services.make_larp(ann, photo(), "speaker", "", True, 200, storage, images) for _ in range(25)]
        return await asyncio.gather(*tries, return_exceptions=True)

    results = asyncio.run(go())
    assert sum(isinstance(r, bytes) for r in results) == len(images.sent) == 10
    assert sum(isinstance(r, OutOfLarps) for r in results) == 15


@needs_postgres
def test_inactive_users_are_deleted_with_their_events(owner):
    gone, back = sign_in("gone"), sign_in("back")
    owner.execute("UPDATE events SET at = %s", (NOW - timedelta(days=91),))
    assert sign_in("back") == back
    assert owner.execute("SELECT DISTINCT user_id FROM events").fetchall() == [(back,)]
    with pytest.raises(UnknownUser):
        asyncio.run(services.visit(gone, storage))


@needs_postgres
def test_app_role_cannot_read_emails_or_change_history(owner):
    with psycopg.connect(URL, autocommit=True) as app:
        for sql in ("SELECT email FROM users", "SELECT * FROM generations", "DELETE FROM events", "UPDATE events SET live = false"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                app.execute(sql)


def test_unreachable_database_is_reported_as_down(monkeypatch):
    monkeypatch.setattr("larpcam.config.DATABASE_URL", "postgresql://127.0.0.1:1/none")
    with pytest.raises(StorageDown):
        sign_in()
