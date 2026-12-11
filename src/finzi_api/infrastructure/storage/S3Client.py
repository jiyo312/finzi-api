import logging
from functools import lru_cache
from typing import BinaryIO

import boto3

from finzi_api.config import get_settings
from finzi_api.core.errors import BadGatewayError, ServiceUnavailableError

logger = logging.getLogger(__name__)


class S3Client:
    """Thin wrapper around the boto3 S3 client for one bucket."""

    def __init__(self, bucket: str, region: str | None = None, endpoint_url: str | None = None):
        self._bucket = bucket
        self._client = boto3.client("s3", region_name=region, endpoint_url=endpoint_url)

    def upload(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        try:
            self._client.upload_fileobj(
                fileobj,
                self._bucket,
                key,
                ExtraArgs={"ContentType": content_type, "ServerSideEncryption": "AES256"},
            )
        except Exception as exc:  # boto3 raises many error types
            raise BadGatewayError("Failed to store file") from exc

    def download(self, key: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()
        except Exception as exc:  # boto3 raises many error types
            raise BadGatewayError("Failed to read file") from exc


@lru_cache
def get_s3_client() -> S3Client:
    settings = get_settings()
    logger.info("Loaded settings: %s", settings)

    if not settings.s3_bucket:
        raise ServiceUnavailableError("Storage unavailable")
    return S3Client(settings.s3_bucket, settings.aws_region, settings.s3_endpoint_url)
