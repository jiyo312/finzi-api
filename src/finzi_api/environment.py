"""Fills os.environ before the rest of the API reads it.

ENVIRONMENT picks where settings come from:

- LOCAL (the default): the process environment and the project-root .env file. Set
  ENVIRONMENT in the real environment to use anything else; a value in .env is ignored.
- Anything else (for example DEV or PROD): AWS. Plain settings come from Parameter Store
  and secrets come from Secrets Manager.

Layout in AWS for ENVIRONMENT=PROD:

- Parameter Store: one parameter per setting, ``/finzi/prod/S3_BUCKET``. The setting name is
  the last part of the parameter name. Both String and SecureString parameters are read.
- Secrets Manager: one secret named ``/finzi/prod/secrets`` that holds a JSON object of
  setting names to values, ``{"OPENAI_API_KEY": "...", "POSTGRES_PASSWORD": "..."}``.

A variable that is already set in the real environment is never replaced, so it can still
override AWS for one run. ENVIRONMENT and AWS_REGION (or AWS_DEFAULT_REGION) are the only values that must be set
on the host itself, because they are needed to reach AWS.
"""

import json
import logging
import os
from pathlib import Path

import boto3
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

LOCAL = "LOCAL"

# Project root: src/finzi_api/environment.py -> src/ -> root
_DOTENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def _region() -> str | None:
    """The AWS region from AWS_REGION. boto3 only reads AWS_DEFAULT_REGION by itself, so
    it is passed explicitly. None falls back to AWS_DEFAULT_REGION or the AWS config file.
    """
    return os.environ.get("AWS_REGION") or None


def get_environment() -> str:
    """The deployment name in upper case, LOCAL when ENVIRONMENT is not set."""
    return (os.environ.get("ENVIRONMENT") or LOCAL).strip().upper()


def _fetch_parameters(prefix: str) -> dict[str, str]:
    """Every parameter under ``prefix``, keyed by the last part of its name."""
    ssm = boto3.client("ssm", region_name=_region())
    paginator = ssm.get_paginator("get_parameters_by_path")
    values: dict[str, str] = {}
    for page in paginator.paginate(Path=prefix, Recursive=True, WithDecryption=True):
        for parameter in page["Parameters"]:
            values[parameter["Name"].rsplit("/", 1)[-1]] = parameter["Value"]
    return values


def _fetch_secrets(secret_id: str) -> dict[str, str]:
    """The key/value pairs stored in one JSON secret."""
    response = boto3.client("secretsmanager", region_name=_region()).get_secret_value(
        SecretId=secret_id
    )
    data = json.loads(response["SecretString"])
    if not isinstance(data, dict):
        raise ValueError(f"Secret {secret_id} must hold a JSON object")
    return {key: str(value) for key, value in data.items()}


def load_environment() -> None:
    """Load settings for the current ENVIRONMENT into os.environ.

    Raises:
        RuntimeError: If ENVIRONMENT is not LOCAL and AWS can't supply the settings. The
            API stops at startup instead of running with missing settings.
    """
    # ENVIRONMENT must come from the real environment. A .env file is read only for LOCAL,
    # so a stray .env on a server can't take precedence over what AWS holds.
    environment = get_environment()
    if environment == LOCAL:
        load_dotenv(_DOTENV_PATH)
        return
    name = environment.lower()
    try:
        values = _fetch_parameters(f"/finzi/{name}/")
        values.update(_fetch_secrets(f"/finzi/{name}/secrets"))
    except Exception as exc:  # boto3 raises many error types
        raise RuntimeError(
            f"Could not load settings for ENVIRONMENT={environment} from AWS "
            f"Parameter Store (/finzi/{name}/) and Secrets Manager (/finzi/{name}/secrets): "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    for key, value in values.items():
        os.environ.setdefault(key, value)
    # Names only, never values
    logger.info("Loaded %d settings from AWS for %s", len(values), environment)
