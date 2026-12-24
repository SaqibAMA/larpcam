import os

import httpx
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError

import audit


def required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. See README.md.")
    return value


required("DATABASE_URL")
BASE_URL = required("BASE_URL").rstrip("/")
SESSION = {
    "secret_key": required("SESSION_SECRET"),
    "https_only": BASE_URL.startswith("https://"),
    "same_site": "lax",
    "max_age": 7 * 24 * 60 * 60,
}

oauth = OAuth()
oauth.register(
    "google",
    client_id=required("GOOGLE_CLIENT_ID"),
    client_secret=required("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
)

router = APIRouter(prefix="/auth")


@router.get("/login")
async def login(request: Request):
    return await oauth.google.authorize_redirect(request, f"{BASE_URL}/auth/callback", prompt="select_account")


@router.get("/callback")
async def callback(request: Request):
    try:
        token = await oauth.google.authorize_access_token(request)
        claims = token["userinfo"]
        user = {"user": claims["sub"], "email": claims["email"], "name": claims.get("name", "")}
    except (OAuthError, JoseError, httpx.HTTPError, KeyError, ValueError):
        request.session.clear()
        return RedirectResponse("/?signin=failed", 303)
    request.session.clear()
    request.session.update(user)
    await audit.record(user, "sign_in")
    return RedirectResponse("/?signin=ok", 303)


@router.post("/logout", status_code=204)
async def logout(request: Request) -> Response:
    if request.session.get("email"):
        await audit.record(request.session, "sign_out")
    request.session.clear()
    return Response(status_code=204)
