import httpx
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError

from larpcam import config
from larpcam.entrypoints.dependencies import Storage
from larpcam.service_layer import services
from larpcam.service_layer.ports import StorageDown

oauth = OAuth()
oauth.register(
    "google",
    client_id=config.GOOGLE_CLIENT_ID,
    client_secret=config.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
)

router = APIRouter(prefix="/auth")


@router.get("/login")
async def login(request: Request):
    return await oauth.google.authorize_redirect(request, f"{config.BASE_URL}/auth/callback", prompt="select_account")


@router.get("/callback")
async def callback(request: Request, storage: Storage):
    try:
        claims = (await oauth.google.authorize_access_token(request))["userinfo"]
        user_id = await services.sign_in("google", claims["sub"], claims["email"], claims.get("name", ""), storage)
    except (OAuthError, JoseError, httpx.HTTPError, KeyError, ValueError, StorageDown):
        request.session.clear()
        return RedirectResponse("/?signin=failed", 303)
    request.session.clear()
    request.session["user_id"] = user_id
    return RedirectResponse("/?signin=ok", 303)


@router.post("/logout", status_code=204)
async def logout(request: Request, storage: Storage) -> Response:
    if user_id := request.session.get("user_id"):
        await services.sign_out(user_id, storage)
    request.session.clear()
    return Response(status_code=204)
