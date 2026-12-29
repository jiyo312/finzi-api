import logging
from functools import lru_cache
from typing import BinaryIO

import boto3

from finzi_api.config import get_settings
from finzi_api.core.errors import BadGatewayError, ServiceUnavailableError

logger = logging.getLogger(__name__)


class S3Client:
    """Thin wrapper around the boto3 S3 client for one bucket."""

    def __init__(
        self, bucket: str, region: str | None = None, endpoint_url: str | None = None
    ):
        self._bucket = bucket
        self._client = boto3.client("s3", region_name=region, endpoint_url=endpoint_url)

    def check(self) -> None:
        """Raise if the bucket can't be reached with the current credentials."""
        self._client.head_bucket(Bucket=self._bucket)

    def upload(self, key: str, fileobj: BinaryIO, content_type: str) -> None:
        try:
            self._client.upload_fileobj(
                fileobj,
                self._bucket,
                key,
                ExtraArgs={
                    "ContentType": content_type,
                    "ServerSideEncryption": "AES256",
                },
            )
        except Exception as exc:  # boto3 raises many error types
            raise BadGatewayError("Failed to store file") from exc

    def download(self, key: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()
        except Exception as exc:  # boto3 raises many error types
            raise BadGatewayError("Failed to read file") from exc

    def download_if_exists(self, key: str) -> bytes | None:
        """Read an object, or return None if there is no object with this key."""
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()
        except self._client.exceptions.NoSuchKey:
            return None
        except Exception as exc:  # boto3 raises many error types
            raise BadGatewayError("Failed to read file") from exc

    def delete_prefix(self, prefix: str) -> int:
        """Delete every object whose key starts with ``prefix``; return how many."""
        deleted = 0
        try:
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                objects = [{"Key": item["Key"]} for item in page.get("Contents", [])]
                if not objects:
                    continue
                self._client.delete_objects(
                    Bucket=self._bucket, Delete={"Objects": objects, "Quiet": True}
                )
                deleted += len(objects)
        except Exception as exc:  # boto3 raises many error types
            raise BadGatewayError("Failed to delete files") from exc
        return deleted


@lru_cache
def get_s3_client() -> S3Client:
    settings = get_settings()
    logger.info("Loaded settings: %s", settings)

    if not settings.s3_bucket:
        raise ServiceUnavailableError("Storage unavailable")
    return S3Client(settings.s3_bucket, settings.aws_region, settings.s3_endpoint_url)
