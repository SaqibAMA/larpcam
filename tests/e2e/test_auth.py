import base64
import json
import time
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import RSAKey

from larpcam.entrypoints import auth, web

GOOGLE_KEY = RSAKey.generate_key(2048, {"kid": "google"})
ATTACKER_KEY = RSAKey.generate_key(2048, {"kid": "google"})
METADATA = {
    "issuer": "https://accounts.google.com",
    "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
    "id_token_signing_alg_values_supported": ["RS256"],
    "jwks": {"keys": [GOOGLE_KEY.as_dict(private=False)]},
}


@pytest.fixture
def sign_in(monkeypatch):
    async def metadata():
        return METADATA

    monkeypatch.setattr(auth.oauth.google, "load_server_metadata", metadata)

    def run(key=GOOGLE_KEY, state=None, alg="RS256", **claims):
        browser = TestClient(web.app, follow_redirects=False)
        query = parse_qs(urlparse(browser.get("/auth/login").headers["location"]).query)
        now = int(time.time())
        claims = {
            "iss": METADATA["issuer"], "aud": "larpcam", "sub": "42", "email": "a@example.com", "name": "A", "iat": now, "exp": now + 600,
            "nonce": query["nonce"][0], **claims,
        }

        async def tokens(**kwargs):
            assert kwargs["code_verifier"]
            return {"id_token": jwt.encode({"alg": alg, "kid": "google"}, claims, key)}

        monkeypatch.setattr(auth.oauth.google, "fetch_access_token", tokens)
        r = browser.get("/auth/callback", params={"code": "x", "state": state or query["state"][0]})
        return browser, r.headers["location"], query

    return run


def test_valid_google_token_signs_in(sign_in, storage):
    browser, location, query = sign_in()
    assert location == "/?signin=ok"
    assert query["scope"] == ["openid email profile"] and query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == ["http://testserver/auth/callback"]
    session = json.loads(base64.b64decode(browser.cookies["session"].split(".")[0]))
    assert session == {"user_id": 1}
    assert browser.get("/api/config").status_code == 200
    browser.post("/auth/logout")
    assert storage.kinds == ["sign_in", "visit", "sign_out"]
    assert storage.users["google", "42"].email == "a@example.com"
    assert browser.get("/api/config").status_code == 401


@pytest.mark.parametrize(
    "bad",
    [
        {"key": ATTACKER_KEY}, {"aud": "someone-else"}, {"iss": "https://evil.example"}, {"nonce": "replayed"},
        {"exp": int(time.time()) - 3600}, {"state": "forged"},
    ],
    ids=["signature", "audience", "issuer", "nonce", "expired", "state"],
)
def test_bad_google_tokens_are_rejected(sign_in, bad):
    browser, location, _ = sign_in(**bad)
    assert location == "/?signin=failed"
    assert browser.get("/api/config").status_code == 401


def test_session_expires(browser, monkeypatch):
    assert browser.get("/api/config").status_code == 200
    real = time.time
    monkeypatch.setattr("time.time", lambda: real() + web.SESSION_SECONDS + 60)
    assert browser.get("/api/config").status_code == 401


def test_sign_in_fails_cleanly_when_the_database_is_down(sign_in, storage):
    storage.down = True
    browser, location, _ = sign_in()
    assert location == "/?signin=failed"
    assert browser.get("/api/config").status_code == 401
