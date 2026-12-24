import pytest
from fastapi.testclient import TestClient

from larpcam import config
from larpcam.domain.exceptions import BadPhoto, LarpError
from larpcam.entrypoints.web import ERRORS, app
from larpcam.service_layer.ports import ImageRefused
from tests.e2e.conftest import cookie
from tests.fakes import photo


def post(browser, raw=None, headers=None, **data):
    data = {"larp_id": "speaker", "consent": "true", "live": "true", **data}
    return browser.post("/api/larp", files={"photo": raw or photo()}, data=data, headers=headers)


def test_signed_in_user_makes_a_larp(browser, storage):
    assert len(browser.get("/api/config").json()["larps"]) == 10
    r = post(browser)
    assert (r.status_code, r.content, r.headers["cache-control"]) == (200, photo(), "no-store")
    assert storage.kinds == ["sign_in", "visit", "larp_started", "larp_made"]


def test_errors_are_explained(browser, images):
    images.error = ImageRefused()
    assert post(browser).status_code == 422
    r = post(browser, b"junk")
    assert (r.status_code, r.json()["detail"]) == (400, "Couldn't read that photo. Try a JPG, PNG or WebP.")


def test_every_error_has_a_message():
    def leaves(cls):
        return [cls] if not cls.__subclasses__() else [x for c in cls.__subclasses__() for x in leaves(c)]

    assert set(leaves(LarpError)) == {*ERRORS, BadPhoto}


def test_client_cannot_opt_out_of_paying_once_launched(browser, storage, monkeypatch):
    monkeypatch.setattr(config, "PAPER_ALLOWED", False)
    assert post(browser, live="false").status_code == 200
    assert "larp_started" in storage.kinds


def test_visit_is_recorded_once_a_day(browser, storage):
    browser.get("/api/config")
    browser.get("/api/config")
    assert storage.kinds == ["sign_in", "visit"]


def test_every_api_route_needs_a_valid_session():
    routes = [("GET", "/api/config"), ("GET", "/api/allowance"), ("POST", "/api/larp"), ("GET", "/api/anything-added-later")]
    cookies = [{}, {"session": cookie({"user_id": 1}, secret="forged")}, {"session": cookie({"user": "old", "email": "a@x"})}]
    for stranger in [TestClient(app, cookies=c) for c in cookies]:
        for method, path in routes:
            assert stranger.request(method, path).status_code == 401, path


def test_deleted_user_is_signed_out(storage):
    stranger = TestClient(app, cookies={"session": cookie({"user_id": 99})})
    r = stranger.get("/api/config")
    assert r.status_code == 401 and "expires=Thu, 01 Jan 1970" in r.headers["set-cookie"]


def test_uploads_never_touch_the_disk(browser, monkeypatch):
    def no_disk(*args, **kwargs):
        raise AssertionError("upload written to disk")

    monkeypatch.setattr("tempfile.TemporaryFile", no_disk)
    assert post(browser, photo() + b"\0" * 3_000_000).status_code == 200


def test_oversized_upload_is_refused(browser, images):
    assert post(browser, photo() + b"\0" * 5_000_000).status_code == 413
    assert not images.sent


@pytest.mark.parametrize("site, status", [("cross-site", 403), ("same-site", 403), ("same-origin", 200)])
def test_other_websites_cannot_spend_our_credits(browser, images, site, status):
    assert post(browser, headers={"sec-fetch-site": site}).status_code == status
    assert len(images.sent) == (status == 200)


@pytest.mark.parametrize("path", ["/", "/app.js", "/api/config", "/missing"])
def test_security_headers_are_on_every_response(browser, path):
    headers = browser.get(path).headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert "unsafe" not in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("path", ["/main.py", "/.env", "/..%2f.env", "/%2e%2e/main.py", "/docs", "/openapi.json"])
def test_source_and_secrets_are_not_served(browser, path):
    assert browser.get(path).status_code == 404


def test_allowance_counts_down(browser, storage):
    assert browser.get("/api/allowance").json() == {"left": 10, "perDay": 3}
    storage.down = True
    assert browser.get("/api/allowance").status_code == 503
