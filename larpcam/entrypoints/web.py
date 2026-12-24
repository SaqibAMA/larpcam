from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.formparsers import MultiPartParser
from starlette.middleware.sessions import SessionMiddleware

from larpcam import config
from larpcam.domain import exceptions
from larpcam.domain.allowance import RETURN_DAY_LARPS
from larpcam.domain.larps import LARPS
from larpcam.entrypoints import auth
from larpcam.entrypoints.dependencies import LiveImages, Paper, Storage
from larpcam.entrypoints.security import MAX_UPLOAD_BYTES, SIGN_IN, TOO_BIG, secure
from larpcam.service_layer import ports, services

# Starlette writes uploads above this size (1 MB by default) to a temp file on disk.
MultiPartParser.spool_max_size = MAX_UPLOAD_BYTES
STATIC = Path(__file__).parents[2] / "static"
SESSION_SECONDS = 7 * 24 * 60 * 60
ERRORS = {
    services.NoConsent: (400, "Confirm everyone in the photo is 18+ and okay with this first."),
    exceptions.UnknownLarp: (400, "Unknown larp."),
    ports.UnknownUser: (401, SIGN_IN),
    ports.ImageRefused: (422, "The AI refused that one. Try another photo or a tamer twist."),
    exceptions.OutOfLarps: (429, "You're all larped out. Touch grass, come back tomorrow."),
    exceptions.EveryoneOutOfLarps: (429, "LARP Cam is all larped out today. Come back tomorrow."),
    services.ImageFailed: (502, "The larp machine jammed. Give it another go."),
    ports.StorageDown: (503, "The larp machine is napping. Try again in a minute."),
}

app = FastAPI(title="LARP Cam", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(auth.router)
app.middleware("http")(secure)
# Added after `secure` so that it runs first and the session is ready to check.
app.add_middleware(
    SessionMiddleware, secret_key=config.SESSION_SECRET, max_age=SESSION_SECONDS, same_site="lax",
    https_only=config.BASE_URL.startswith("https://"),
)


@app.exception_handler(exceptions.LarpError)
async def explain(request: Request, error: exceptions.LarpError) -> JSONResponse:
    if isinstance(error, ports.UnknownUser):
        request.session.clear()
    status, message = (400, str(error)) if isinstance(error, exceptions.BadPhoto) else ERRORS[type(error)]
    return JSONResponse({"detail": message}, status)


@app.get("/api/config")
async def read_config(request: Request, storage: Storage):
    today = datetime.now(UTC).date().isoformat()
    if request.session.get("day") != today:
        await services.visit(request.session["user_id"], storage)
        request.session["day"] = today
    return {
        "paperAllowed": config.PAPER_ALLOWED,
        "larps": [{"id": k, **{f: v[f] for f in ("tab", "name", "blurb")}} for k, v in LARPS.items()],
    }


@app.get("/api/allowance")
async def read_allowance(request: Request, storage: Storage):
    return {"left": await services.larps_left(request.session["user_id"], storage), "perDay": RETURN_DAY_LARPS}


@app.post("/api/larp")
async def larp(
    request: Request,
    storage: Storage,
    live_images: LiveImages,
    paper: Paper,
    photo: Annotated[bytes, File()],
    larp_id: Annotated[str, Form()],
    consent: Annotated[bool, Form()] = False,
    twist: Annotated[str, Form(max_length=200)] = "",
    live: Annotated[bool, Form()] = False,
):
    if len(photo) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, TOO_BIG)
    images = live_images if live or not config.PAPER_ALLOWED else paper
    result = await services.make_larp(
        request.session["user_id"], photo, larp_id, twist, consent, config.TOTAL_DAILY, storage, images
    )
    return Response(result, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


app.mount("/", StaticFiles(directory=STATIC, html=True))
