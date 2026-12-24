import os

import pytest

os.environ.update(
    BASE_URL="http://testserver", SESSION_SECRET="test", GOOGLE_CLIENT_ID="larpcam", GOOGLE_CLIENT_SECRET="secret",
    DATABASE_URL="postgresql://127.0.0.1:1/none",
)


@pytest.fixture(autouse=True)
def events(monkeypatch):
    import audit

    seen = []

    async def record(user, event, larp=None, live=None, model=None, seconds=None):
        seen.append((user["email"], event, larp, live))

    monkeypatch.setattr(audit, "record", record)
    return seen
