import io
import logging
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from starlette.middleware.sessions import SessionMiddleware
from starlette.formparsers import MultiPartParser

import audit
import auth
import imagegen
from larps import LARPS, build_prompt

MAX_UPLOAD_BYTES = 4 * 1024 * 1024
# Starlette writes uploads above this size (1 MB by default) to a temp file on disk.
MultiPartParser.spool_max_size = MAX_UPLOAD_BYTES
MAX_PIXELS = 12_000_000
MIN_SIDE = 256
MAX_ASPECT = 3
SEND_SIDE = 1024
PAPER_ALLOWED = os.getenv("LARP_MODE", "debug") != "live"
STATIC = Path(__file__).parent / "static"

TOO_BIG = "That photo is too big. Try a smaller one."
SECURITY_HEADERS = {
    "Content-Security-Policy": "; ".join([
        "default-src 'none'",
        "script-src 'self' https://www.googletagmanager.com",
        "style-src 'self' https://fonts.googleapis.com",
        "font-src https://fonts.gstatic.com",
        "img-src 'self' blob: data: https://*.google-analytics.com https://www.googletagmanager.com",
        "connect-src 'self' https://*.google-analytics.com https://analytics.google.com https://*.analytics.google.com https://www.googletagmanager.com",
        "form-action 'self'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    ]),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="LARP Cam", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(auth.router)


def refusal(request: Request) -> JSONResponse | None:
    if request.url.path.startswith("/api") and not request.session.get("email"):
        return JSONResponse({"detail": "Sign in to keep larping."}, 401)
    if request.method != "POST":
        return None
    if request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return JSONResponse({"detail": "Larps can only be made on LARP Cam."}, 403)
    length = request.headers.get("content-length", "0")
    if not length.isdecimal() or int(length) > MAX_UPLOAD_BYTES + 64 * 1024:
        return JSONResponse({"detail": TOO_BIG}, 413)
    return None


@app.middleware("http")
async def secure(request: Request, call_next):
    response = refusal(request) or await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


# Added after `secure` so that it runs first and the session is ready to check.
app.add_middleware(SessionMiddleware, **auth.SESSION)


async def spend_credit(user: dict, larp_id: str) -> None:
    try:
        out = await audit.reserve(user, larp_id, imagegen.MODEL)
    except audit.DOWN as e:
        log.error("larp blocked, allowance check failed: %s", type(e).__name__)
        raise HTTPException(503, "The larp machine is napping. Try again in a minute.") from e
    if out == "everyone":
        raise HTTPException(429, "LARP Cam is all larped out today. Come back tomorrow.")
    if out == "user":
        raise HTTPException(429, "You're all larped out. Touch grass, come back tomorrow.")


def to_jpeg(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def clean_photo(raw: bytes) -> bytes:
    """Return an upright JPEG, at most SEND_SIDE px a side, with EXIF (including GPS) removed."""
    try:
        img = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"])
        if img.width * img.height > MAX_PIXELS:
            raise HTTPException(400, "That photo is enormous. Try one under 12 megapixels.")
        if min(img.size) < MIN_SIDE:
            raise HTTPException(400, f"That photo is tiny. It needs to be at least {MIN_SIDE}px on each side.")
        if max(img.size) > MAX_ASPECT * min(img.size):
            raise HTTPException(400, "That photo is too long and thin. Crop it and try again.")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:
        raise HTTPException(400, "Couldn't read that photo. Try a JPG, PNG or WebP.") from e
    img.thumbnail((SEND_SIDE, SEND_SIDE))
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    return to_jpeg(clean)


@app.get("/api/config")
async def config(request: Request):
    today = datetime.now(UTC).date().isoformat()
    if request.session.get("day") != today:
        request.session["day"] = today
        await audit.record(request.session, "visit")
    return {
        "paperAllowed": PAPER_ALLOWED,
        "larps": [{"id": k, **{f: v[f] for f in ("tab", "emoji", "name", "blurb")}} for k, v in LARPS.items()],
    }


@app.post("/api/larp")
async def larp(
    request: Request,
    photo: Annotated[bytes, File()],
    larp_id: Annotated[str, Form()],
    consent: Annotated[bool, Form()] = False,
    twist: Annotated[str, Form(max_length=200)] = "",
    live: Annotated[bool, Form()] = False,
):
    if not consent:
        raise HTTPException(400, "Confirm everyone in the photo is 18+ and okay with this first.")
    if larp_id not in LARPS:
        raise HTTPException(400, "Unknown larp.")
    if len(photo) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, TOO_BIG)
    live = live or not PAPER_ALLOWED
    clean = await run_in_threadpool(clean_photo, photo)
    if live:
        await spend_credit(request.session, larp_id)
    started = time.monotonic()

    async def record(event: str) -> None:
        model = imagegen.MODEL if live else None
        await audit.record(request.session, event, larp_id, live, model, round(time.monotonic() - started, 1))

    try:
        result = await imagegen.edit(clean, build_prompt(larp_id, twist.strip()), live)
    except imagegen.Rejected:
        await record("larp_refused")
        raise HTTPException(422, "The AI refused that one. Try another photo or a tamer twist.")
    except Exception:
        log.exception("image generation failed")
        await record("larp_failed")
        raise HTTPException(502, "The larp machine jammed. Give it another go.")
    await record("larp_made")
    return Response(result, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


app.mount("/", StaticFiles(directory=STATIC, html=True))
