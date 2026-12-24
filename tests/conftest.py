import os

import pytest

os.environ.update(
    BASE_URL="http://testserver", SESSION_SECRET="test", GOOGLE_CLIENT_ID="larpcam", GOOGLE_CLIENT_SECRET="secret",
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", "postgresql://127.0.0.1:1/none"),
)

from tests.fakes import FakeImages, FakeStorage


@pytest.fixture
def storage():
    return FakeStorage()


@pytest.fixture
def images():
    return FakeImages()
