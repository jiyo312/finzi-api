import logging
from email.message import EmailMessage
from functools import lru_cache

import aiosmtplib

from finzi_api.config import get_settings
from finzi_api.core.errors import BadGatewayError, ServiceUnavailableError

logger = logging.getLogger(__name__)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
# Seconds to wait for Gmail before giving up
TIMEOUT = 15


class GmailClient:
    """Sends plain text emails from one Gmail account over SMTP, with an app password."""

    def __init__(self, address: str, app_password: str):
        self._address = address
        self._app_password = app_password

    async def check(self) -> None:
        """Connect and sign in to Gmail without sending anything; raise on failure."""
        smtp = aiosmtplib.SMTP(
            hostname=SMTP_HOST,
            port=SMTP_PORT,
            username=self._address,
            password=self._app_password,
            start_tls=True,
            timeout=TIMEOUT,
        )
        async with smtp:
            await smtp.noop()

    async def send(self, recipient: str, subject: str, body: str) -> None:
        """Send one email from the Gmail account.

        Raises:
            ValueError: If the recipient or subject contains a line break.
            BadGatewayError: If Gmail refused the email or could not be reached.
        """
        message = EmailMessage()
        # EmailMessage rejects line breaks in headers, so none can be injected
        message["From"] = self._address
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        try:
            await aiosmtplib.send(
                message,
                hostname=SMTP_HOST,
                port=SMTP_PORT,
                username=self._address,
                password=self._app_password,
                start_tls=True,
                timeout=TIMEOUT,
            )
        except (aiosmtplib.SMTPException, OSError) as exc:
            logger.exception("Could not send the email")
            raise BadGatewayError("Failed to send email") from exc


@lru_cache
def get_gmail_client() -> GmailClient:
    settings = get_settings()
    if not settings.gmail_address or not settings.gmail_app_password:
        raise ServiceUnavailableError("Email unavailable")
    return GmailClient(settings.gmail_address, settings.gmail_app_password)
