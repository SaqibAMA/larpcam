from fastapi import Request
from fastapi.responses import JSONResponse

MAX_UPLOAD_BYTES = 4 * 1024 * 1024
TOO_BIG = "That photo is too big. Try a smaller one."
SIGN_IN = "Sign in to keep larping."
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


def refusal(request: Request) -> JSONResponse | None:
    if request.url.path.startswith("/api") and not request.session.get("user_id"):
        return JSONResponse({"detail": SIGN_IN}, 401)
    if request.method != "POST":
        return None
    if request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return JSONResponse({"detail": "Larps can only be made on LARP Cam."}, 403)
    length = request.headers.get("content-length", "0")
    if not length.isdecimal() or int(length) > MAX_UPLOAD_BYTES + 64 * 1024:
        return JSONResponse({"detail": TOO_BIG}, 413)
    return None


async def secure(request: Request, call_next):
    response = refusal(request) or await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response
