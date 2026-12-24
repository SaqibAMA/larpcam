import asyncio
import time
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import RSAKey

import audit
import auth
import main
from test_main import client, photo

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
        browser = TestClient(main.app, follow_redirects=False)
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


def test_valid_google_token_signs_in(sign_in, events):
    browser, location, query = sign_in()
    assert location == "/?signin=ok"
    assert query["scope"] == ["openid email profile"] and query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == ["http://testserver/auth/callback"]
    assert browser.get("/api/config").status_code == 200
    browser.post("/auth/logout")
    assert events == [("a@example.com", "sign_in", None, None), ("a@example.com", "sign_out", None, None)]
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


def test_every_api_route_needs_a_valid_session():
    routes = [("GET", "/api/config"), ("POST", "/api/larp"), ("GET", "/api/anything-added-later")]
    strangers = [client(user=None), client(secret="forged"), client(user="")]
    for stranger in strangers:
        for method, path in routes:
            assert stranger.request(method, path).status_code == 401, path


def test_session_expires(monkeypatch):
    signed_in = client()
    assert signed_in.get("/api/config").status_code == 200
    real = time.time
    monkeypatch.setattr("time.time", lambda: real() + auth.SESSION["max_age"] + 60)
    assert signed_in.get("/api/config").status_code == 401


def test_daily_limit_is_per_user(monkeypatch, events):
    main.usage.clear()
    monkeypatch.setattr(main, "PER_USER_DAILY", 1)

    async def fake(image, prompt):
        return photo()

    monkeypatch.setitem(main.imagegen.PROVIDERS, "openai", fake)
    larp = lambda user: client(user).post(
        "/api/larp", files={"photo": photo()}, data={"larp_id": "speaker", "consent": "true", "live": "true"}
    ).status_code
    assert [larp("a"), larp("a"), larp("b")] == [200, 429, 200]
    assert events == [(f"{u}@example.com", "larp_made", "speaker", True) for u in "ab"]


REAL_RECORD = audit.record


def test_database_outage_does_not_break_the_app(caplog):
    asyncio.run(REAL_RECORD({"user": "1", "name": "A", "email": "a@example.com"}, "sign_in"))
    assert "audit write failed: sign_in" in caplog.text
    assert "a@example.com" not in caplog.text
