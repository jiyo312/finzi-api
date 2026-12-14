import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from finzi_api.config import get_settings
from finzi_api.core.error_handlers import register_error_handlers
from finzi_api.features.categories.route import router as categories_router
from finzi_api.features.currencies.route import router as currencies_router
from finzi_api.features.receipts.route import router as receipts_router
from finzi_api.features.transactions.route import router as transactions_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Finzi API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)

app.include_router(receipts_router, prefix="/api/v1")
app.include_router(transactions_router, prefix="/api/v1")
app.include_router(categories_router, prefix="/api/v1")
app.include_router(currencies_router, prefix="/api/v1")
