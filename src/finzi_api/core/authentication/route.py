

import os
from typing import Annotated

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from finzi_api.core.security.oidc import oauth
from finzi_api.core.sessions.dependencies import get_session_service
from finzi_api.core.sessions.service import SESSION_LIFETIME, SessionService
from finzi_api.core.users.dependencies import get_user_service
from finzi_api.core.users.service import UserService

router = APIRouter(prefix="/auth", tags=["Authentication"])

FRONTEND_URL = os.environ["FRONTEND_URL"]
GOOGLE_REDIRECT_URI = os.environ["GOOGLE_REDIRECT_URI"]


def _login_failed(reason: str) -> RedirectResponse:
    return RedirectResponse(url=f"{FRONTEND_URL}/login?error={reason}", status_code=302)


@router.get("/google")
async def google_login(request: Request):
    return await oauth.google.authorize_redirect(
        request,
        GOOGLE_REDIRECT_URI,
    )


@router.get("/google/callback")
async def google_callback(
    request: Request,
    user_service: Annotated[UserService, Depends(get_user_service)],
    session_service: Annotated[SessionService, Depends(get_session_service)],
):
    # Exchange the authorization code for tokens. Authlib checks the state and
    # validates the ID token (signature, iss, aud, exp, nonce).
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError:
        # The user denied access, the state did not match, or the token was invalid
        return _login_failed("oauth_failed")

    user_info = token["userinfo"]

    # Only trust accounts whose email Google has verified
    if not user_info.get("email_verified"):
        return _login_failed("email_not_verified")

    # The database session is synchronous, so run it off the event loop
    user = await run_in_threadpool(
        user_service.find_or_create_by_identity,
        issuer=user_info["iss"],
        provider="google",
        provider_user_id=user_info["sub"],
        email=user_info.get("email"),
        name=user_info.get("name"),
    )

    # Start an application session for this user
    session = await run_in_threadpool(session_service.create_for_user, user.id)

    response = RedirectResponse(
        url=f"{FRONTEND_URL}/dashboard",
        status_code=302,
    )

    # HttpOnly keeps the session id away from JavaScript; it lives as long as the DB session
    response.set_cookie(
        key="session_id",
        value=session.session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=int(SESSION_LIFETIME.total_seconds()),  # 60 * 60 * 24 * 7
        path="/",
    )

    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    session_service: Annotated[SessionService, Depends(get_session_service)],
    session_id: Annotated[str | None, Cookie()] = None,
) -> Response:
    # Safe to call without a session: it still clears the cookie and returns 204
    if session_id:
        await run_in_threadpool(session_service.end, session_id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    # The attributes must match the ones set at login, or the browser keeps the cookie
    response.delete_cookie(
        key="session_id",
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return response
