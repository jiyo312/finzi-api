import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load the project-root .env (two folders above the package: src/ -> root).
# Variables already set in the real environment take precedence over the file.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class Settings:
    s3_bucket: str
    aws_region: str | None
    s3_endpoint_url: str | None
    postgres_host: str
    postgres_port: int
    postgres_user: str
    postgres_password: str = field(repr=False)  # keep the password out of logs
    postgres_db: str
    cors_origins: list[str]
    openai_api_key: str = field(repr=False)  # keep the key out of logs
    openai_model: str
    # Vision model that reads the text from receipt images in /extract
    openai_ocr_model: str
    # Model behind the Ask Finzi chat agent in /conversations/{id}/messages
    openai_chat_model: str
    # The Gmail account the send_email tool sends from, with an app password (not the
    # account password). Leave empty to turn the tool off.
    gmail_address: str
    gmail_app_password: str = field(repr=False)  # keep the password out of logs
    # The public https address of this API, used to make download links that work in an
    # email, for example https://api.finzi.example
    public_api_url: str
    # Enables the destructive DELETE /receipts/all endpoint; keep off outside testing
    allow_data_reset: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings(
        s3_bucket=os.environ.get("S3_BUCKET", ""),
        aws_region=os.environ.get("AWS_REGION"),
        s3_endpoint_url=os.environ.get("S3_ENDPOINT_URL"),
        postgres_host=os.environ.get("POSTGRES_HOST", ""),
        postgres_port=int(os.environ.get("POSTGRES_PORT", "5432")),
        postgres_user=os.environ.get("POSTGRES_USER", ""),
        postgres_password=os.environ.get("POSTGRES_PASSWORD", ""),
        postgres_db=os.environ.get("POSTGRES_DB", ""),
        cors_origins=[
            o
            for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
            if o
        ],
        openai_api_key=os.environ.get("OPENAI_API_KEY", ""),
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        openai_ocr_model=os.environ.get("OPENAI_OCR_MODEL", "gpt-6-luna"),
        openai_chat_model=os.environ.get("OPENAI_CHAT_MODEL", "gpt-6.1-sol"),
        gmail_address=os.environ.get("GMAIL_ADDRESS", ""),
        gmail_app_password=os.environ.get("GMAIL_APP_PASSWORD", ""),
        public_api_url=os.environ.get("PUBLIC_API_URL", "").rstrip("/"),
        allow_data_reset=os.environ.get("ALLOW_DATA_RESET", "").lower()
        in ("1", "true"),
    )
