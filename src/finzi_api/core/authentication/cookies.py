from fastapi import Response


def clear_session_cookie(response: Response) -> None:
    """Tell the browser to drop the session cookie.

    The attributes must match the ones set at login, or the browser keeps the cookie.
    """
    response.delete_cookie(
        key="session_id",
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
