import asyncio
import base64
import json

import itsdangerous
import pytest
from fastapi.testclient import TestClient

from larpcam.entrypoints import dependencies
from larpcam.entrypoints.web import app
from larpcam.service_layer import services


@pytest.fixture(autouse=True)
def fakes(storage, images):
    app.dependency_overrides = {
        dependencies.get_storage: lambda: storage,
        dependencies.get_live_images: lambda: images,
    }
    yield
    app.dependency_overrides = {}


def cookie(session, secret="test"):
    return itsdangerous.TimestampSigner(secret).sign(base64.b64encode(json.dumps(session).encode())).decode()


@pytest.fixture
def browser(storage):
    user_id = asyncio.run(services.sign_in("google", "ann", "ann@example.com", "Ann", storage))
    return TestClient(app, cookies={"session": cookie({"user_id": user_id})})
