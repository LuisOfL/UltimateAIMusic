"""
Centralized configuration loader for the SealMusic backend.

Loading priority:
1. System / container environment variables.
2. Local `backend/.env` file (if it exists).
3. AWS Secrets Manager (`AWS_SECRET_NAME`, defaulting to `sealmusic/backend/env` in `us-east-2`).
"""

import json
import os
from pathlib import Path

import boto3

_LOADED = False


def _load_dotenv_file(env_path: Path) -> None:
    """Loads KEY=VALUE pairs from a .env file without overwriting already defined variables."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _load_aws_secrets_manager() -> None:
    """Loads variables from AWS Secrets Manager if AWS_SECRET_NAME is configured."""
    secret_name = os.environ.get("AWS_SECRET_NAME", "sealmusic/backend/env")
    region = os.environ.get("AWS_REGION", "us-east-2")
    if not secret_name:
        return

    try:
        client = boto3.client("secretsmanager", region_name=region)
        resp = client.get_secret_value(SecretId=secret_name)
        secret_str = resp.get("SecretString")
        if not secret_str:
            return
        data = json.loads(secret_str)
        if isinstance(data, dict):
            for key, value in data.items():
                os.environ.setdefault(str(key), str(value))
    except Exception as exc:
        print(f"[Config] Advertencia: no se pudo leer AWS Secrets Manager ({secret_name}): {exc}")


def load_config() -> None:
    """Initializes environment variables once."""
    global _LOADED
    if _LOADED:
        return
    _load_dotenv_file(Path(__file__).resolve().parent / ".env")
    _load_aws_secrets_manager()
    _LOADED = True


def require_env(name: str) -> str:
    """Retrieves a required environment variable or raises RuntimeError if missing."""
    load_config()
    value = os.environ.get(name)
    if value is None or value == "":
        raise RuntimeError(
            f"Falta la variable de entorno '{name}'. "
            "Configúrala en backend/.env o en AWS Secrets Manager (sealmusic/backend/env)."
        )
    return value


load_config()
