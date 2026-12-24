import os

import httpx
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError


def required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. See README.md.")
    return value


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
    client_kwargs={"scope": "openid", "code_challenge_method": "S256"},
)

router = APIRouter(prefix="/auth")


@router.get("/login")
async def login(request: Request):
    return await oauth.google.authorize_redirect(request, f"{BASE_URL}/auth/callback", prompt="select_account")


@router.get("/callback")
async def callback(request: Request):
    try:
        token = await oauth.google.authorize_access_token(request)
        user = token["userinfo"]["sub"]
    except (OAuthError, JoseError, httpx.HTTPError, KeyError, ValueError):
        request.session.clear()
        return RedirectResponse("/?signin=failed", 303)
    request.session.clear()
    request.session["user"] = user
    return RedirectResponse("/?signin=ok", 303)


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    request.session.clear()
    return Response(status_code=204)
