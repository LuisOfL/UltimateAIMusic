"""
Cargador centralizado de configuración para el backend de SealMusic.

Prioridad de carga:
1. Variables de entorno del sistema / contenedor.
2. Archivo local `backend/.env` (si existe).
3. AWS Secrets Manager (`AWS_SECRET_NAME`, por defecto `sealmusic/backend/env` en `us-east-2`).
"""

import json
import os
from pathlib import Path

import boto3

_LOADED = False


def _load_dotenv_file(env_path: Path) -> None:
    """Carga pares KEY=VALUE desde un archivo .env sin sobrescribir variables ya definidas."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _load_aws_secrets_manager() -> None:
    """Carga variables desde AWS Secrets Manager si AWS_SECRET_NAME está configurado."""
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
    """Inicializa las variables de entorno una sola vez."""
    global _LOADED
    if _LOADED:
        return
    _load_dotenv_file(Path(__file__).resolve().parent / ".env")
    _load_aws_secrets_manager()
    _LOADED = True


def require_env(name: str) -> str:
    """Obtiene una variable de entorno obligatoria o lanza RuntimeError si falta."""
    load_config()
    value = os.environ.get(name)
    if value is None or value == "":
        raise RuntimeError(
            f"Falta la variable de entorno '{name}'. "
            "Configúrala en backend/.env o en AWS Secrets Manager (sealmusic/backend/env)."
        )
    return value


load_config()
