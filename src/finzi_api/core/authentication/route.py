
import os

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from finzi_api.core.security.oidc import oauth

router = APIRouter(prefix="/auth", tags=["Authentication"])

FRONTEND_URL = os.environ["FRONTEND_URL"]
GOOGLE_REDIRECT_URI = os.environ["GOOGLE_REDIRECT_URI"]


@router.get("/google")
async def google_login(request: Request):
    return await oauth.google.authorize_redirect(
        request,
        GOOGLE_REDIRECT_URI,
    )


@router.get("/google/callback")
async def google_callback(request: Request):
    # Exchange authorization code for tokens.
    token = await oauth.google.authorize_access_token(request)

    # Authlib parses and validates the OIDC ID token.
    user_info = token["userinfo"]

    google_sub = user_info["sub"]
    email = user_info.get("email")
    name = user_info.get("name")

    # TODO:
    # 1. Find user identity using Google issuer + sub.
    # 2. Create internal user if it doesn't exist.
    # 3. Create application session in Redis/database.
    # 4. Set your own HttpOnly session cookie.

    response = RedirectResponse(
        url=f"{FRONTEND_URL}/transactions",
        status_code=302,
    )

    # TODO: Set application session cookie here.

    return response
