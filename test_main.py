import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import imagegen
import larps
import main


def photo(size=(600, 400), **save):
    out = io.BytesIO()
    Image.new("RGB", size, "teal").save(out, "JPEG", **save)
    return out.getvalue()


@pytest.fixture
def sent(monkeypatch):
    calls = []

    async def fake(image, prompt):
        calls.append((image, prompt))
        return photo()

    monkeypatch.setitem(imagegen.PROVIDERS, "fake", fake)
    monkeypatch.setenv("IMAGE_PROVIDER", "fake")
    main.usage.clear()
    return calls


def post(raw=None, **data):
    return TestClient(main.app).post(
        "/api/larp", files={"photo": raw or photo()}, data={"larp_id": "speaker", "consent": "true", "live": "true", **data}
    )


def test_larp_returns_selected_providers_image_untouched(sent):
    r = post(twist="everyone in hats")
    assert r.status_code == 200
    assert r.content == photo()
    assert "small local tech meetup" in sent[0][1] and "everyone in hats" in sent[0][1]


def test_photo_is_rotated_and_stripped_of_exif(sent):
    exif = Image.Exif()
    exif[0x0112] = 6
    exif[0x010F] = "SecretPhone"
    post(photo(exif=exif))
    image = Image.open(io.BytesIO(sent[0][0]))
    assert image.size == (400, 600)
    assert not image.getexif()


@pytest.mark.parametrize(
    "raw, data", [(b"not a photo", {}), (photo()[:900], {}), (photo((100, 100)), {}), (photo((2000, 300)), {}), (photo((9000, 6000)), {}), (None, {"consent": "false"}), (None, {"larp_id": "nope"})]
)
def test_bad_requests_never_reach_the_provider(sent, raw, data):
    assert post(raw, **data).status_code == 400
    assert not sent and not main.usage


def test_daily_limits(sent, monkeypatch):
    monkeypatch.setattr(main, "PER_IP_DAILY", 1)
    assert [post().status_code, post().status_code] == [200, 429]
    main.usage.clear()
    monkeypatch.setattr(main, "TOTAL_DAILY", 0)
    assert post().status_code == 429


def test_refusal_is_reported_as_422(monkeypatch, sent):
    async def refuse(image, prompt):
        raise imagegen.Rejected

    monkeypatch.setitem(imagegen.PROVIDERS, "fake", refuse)
    assert post().status_code == 422


def test_large_photo_is_shrunk_before_sending(sent):
    post(photo((4000, 3000)))
    assert Image.open(io.BytesIO(sent[0][0])).size == (1024, 768)


def test_paper_mode_never_calls_the_provider_or_spends_credit(sent):
    assert post(live="false").status_code == 200
    assert not sent and not main.usage


def test_paper_is_unavailable_once_launched(sent, monkeypatch):
    monkeypatch.setattr(main, "PAPER_ALLOWED", False)
    post(live="false")
    assert len(sent) == 1


def test_surprise_is_a_random_larp_with_a_quirk():
    edits = {k: v["prompt"] for k, v in main.LARPS.items() if k != "surprise"}
    for _ in range(50):
        prompt = main.build_prompt("surprise", "hats")
        assert sum(e in prompt for e in edits.values()) == 1
        assert sum(q in prompt for q in larps.QUIRKS) == 1
        assert "hats" in prompt


def test_uploads_never_touch_the_disk(sent, monkeypatch):
    def no_disk(*args, **kwargs):
        raise AssertionError("upload written to disk")

    monkeypatch.setattr("tempfile.TemporaryFile", no_disk)
    big = photo() + b"\0" * 3_000_000
    assert post(big).status_code == 200


@pytest.mark.parametrize("larp_id", larps.LARPS)
def test_every_larp_protects_complexion(larp_id):
    assert "never change anyone's complexion, ethnicity or facial features" in main.build_prompt(larp_id)


def test_forwarded_ip_is_only_trusted_on_vercel(sent, monkeypatch):
    def send(ip):
        return TestClient(main.app).post(
            "/api/larp", files={"photo": photo()}, headers={"x-forwarded-for": ip},
            data={"larp_id": "speaker", "consent": "true", "live": "true"},
        ).status_code

    monkeypatch.setattr(main, "PER_IP_DAILY", 1)
    assert [send("1.1.1.1"), send("2.2.2.2")] == [200, 429]
    main.usage.clear()
    monkeypatch.setenv("VERCEL", "1")
    assert [send("1.1.1.1"), send("2.2.2.2"), send("1.1.1.1")] == [200, 200, 429]


@pytest.mark.parametrize("path", ["/", "/app.js", "/api/config", "/missing"])
def test_security_headers_are_on_every_response(path):
    headers = TestClient(main.app).get(path).headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert "unsafe" not in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("site, status", [("cross-site", 403), ("same-site", 403), ("same-origin", 200)])
def test_other_websites_cannot_spend_our_credits(sent, site, status):
    r = TestClient(main.app).post(
        "/api/larp", files={"photo": photo()}, headers={"sec-fetch-site": site},
        data={"larp_id": "speaker", "consent": "true", "live": "true"},
    )
    assert r.status_code == status
    assert len(sent) == (status == 200)


def test_oversized_upload_is_refused(sent):
    assert post(photo() + b"\0" * 5_000_000).status_code == 413
    assert not sent


@pytest.mark.parametrize("path", ["/main.py", "/.env", "/..%2f.env", "/%2e%2e/main.py", "/docs", "/openapi.json"])
def test_source_and_secrets_are_not_served(path):
    assert TestClient(main.app).get(path).status_code == 404
