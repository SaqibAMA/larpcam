import asyncio
import os

import psycopg
import pytest

import audit

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="needs TEST_DATABASE_URL, a disposable Postgres with schema.sql applied")
ANN, BO = ({"user": n, "name": n, "email": f"{n}@example.com"} for n in ("ann", "bo"))
RECORD, RESERVE = audit.record, audit.reserve


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    with psycopg.connect(URL, user="owner", autocommit=True) as owner:
        owner.execute("TRUNCATE users CASCADE")
        yield owner


def larps(user, tries):
    async def go():
        return await asyncio.gather(*[RESERVE(user, "speaker", "m") for _ in range(tries)])

    return asyncio.run(go()).count(None)


def next_day(db):
    db.execute("UPDATE events SET at = at - interval '1 day'")


def test_ten_on_the_first_day_then_three_per_day_they_show_up(db):
    assert larps(ANN, 14) == 10
    next_day(db)
    assert larps(ANN, 5) == 3
    for _ in range(4):
        next_day(db)
    assert larps(ANN, 5) == 3
    assert larps(BO, 12) == 10


def test_unused_larps_carry_over(db):
    assert larps(ANN, 4) == 4
    next_day(db)
    asyncio.run(RECORD(ANN, "visit"))
    next_day(db)
    assert larps(ANN, 20) == 12


def test_our_failures_are_free(db):
    assert larps(ANN, 10) == 10
    asyncio.run(RECORD(ANN, "larp_failed", "speaker", True))
    assert larps(ANN, 3) == 1


def test_paper_is_free(db):
    asyncio.run(RECORD(ANN, "larp_made", "speaker", False))
    assert larps(ANN, 12) == 10


def test_everyone_shares_the_daily_cap(db, monkeypatch):
    monkeypatch.setattr(audit, "TOTAL_DAILY", 12)
    assert larps(ANN, 10) == 10
    assert larps(BO, 5) == 2
    next_day(db)
    assert larps(BO, 5) == 5
