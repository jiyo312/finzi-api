import logging
import os
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from starlette.middleware.sessions import SessionMiddleware

from finzi_api.config import get_settings
from finzi_api.core.authentication.dependencies import get_current_user_id
from finzi_api.core.error_handlers import register_error_handlers
from finzi_api.core.health.route import public_router as health_public_router
from finzi_api.core.health.route import router as health_router
from finzi_api.features.categories.route import router as categories_router
from finzi_api.features.currencies.route import router as currencies_router
from finzi_api.features.receipts.route import router as receipts_router
from finzi_api.features.transactions.route import router as transactions_router
from finzi_api.core.authentication.route import router as authentication_router
from finzi_api.core.users.route import router as users_router
from finzi_api.features.conversations.route import router as conversations_router

logging.basicConfig(level=logging.INFO)

# The logo is shown as the browser tab icon on the API reference pages.
LOGO_PATH = Path(__file__).parent / "static" / "logo.svg"
LOGO_URL = "/logo.svg"

# Default docs pages are turned off so they can be replaced below with ones that show the logo.
app = FastAPI(title="Finzi API", docs_url=None, redoc_url=None)


@app.get("/logo.svg", include_in_schema=False)
def logo() -> FileResponse:
    return FileResponse(LOGO_PATH, media_type="image/svg+xml")


@app.get("/docs", include_in_schema=False)
def swagger_docs() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_favicon_url=LOGO_URL,
    )


@app.get("/redoc", include_in_schema=False)
def redoc_docs() -> HTMLResponse:
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - ReDoc",
        redoc_favicon_url=LOGO_URL,
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["OAUTH_STATE_SECRET"],
    same_site="lax",
    https_only=True,  # Use HTTPS in production
)

register_error_handlers(app)

_require_session = [Depends(get_current_user_id)]

app.include_router(authentication_router, prefix="")
app.include_router(health_public_router, prefix="")
app.include_router(health_router, prefix="/api/v1")
app.include_router(receipts_router, prefix="/api/v1", dependencies=_require_session)
app.include_router(transactions_router, prefix="/api/v1", dependencies=_require_session)
app.include_router(categories_router, prefix="/api/v1", dependencies=_require_session)
app.include_router(currencies_router, prefix="/api/v1", dependencies=_require_session)
app.include_router(users_router, prefix="/api/v1", dependencies=_require_session)
app.include_router(
    conversations_router, prefix="/api/v1", dependencies=_require_session
)
