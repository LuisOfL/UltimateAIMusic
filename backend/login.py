"""
Authentication and user management service (Amazon Cognito + Amazon RDS PostgreSQL).
"""

import base64
import hashlib
import hmac
import os

import boto3
from fastapi import HTTPException
import psycopg2

from config import require_env

# ── Amazon Cognito Configuration ─────────────────────────────────────────────
AWS_REGION = require_env("AWS_REGION")
COGNITO_CLIENT = boto3.client("cognito-idp", region_name=AWS_REGION)
CLIENT_ID = require_env("COGNITO_CLIENT_ID")
CLIENT_SECRET = os.environ.get("COGNITO_CLIENT_SECRET", "")
USER_POOL_ID = require_env("COGNITO_USER_POOL_ID")

# ── Amazon RDS Configuration (PostgreSQL - OLTP Users) ───────────────────────
DB_HOST = require_env("DB_HOST")
DB_NAME = require_env("DB_USERS_NAME")
DB_USER = require_env("DB_USER")
DB_PASS = require_env("DB_PASSWORD")


def get_secret_hash(username: str) -> str | None:
    """Computes the HMAC-SHA256 signature required by Cognito clients with a Client Secret."""
    if not CLIENT_SECRET:
        return None
    message = username + CLIENT_ID
    dig = hmac.new(
        str(CLIENT_SECRET).encode("utf-8"),
        msg=message.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    return base64.b64encode(dig).decode()


def registrar_usuario(
    email: str,
    password: str,
    username: str,
    birthdate: str,
    country: str,
    state: str,
) -> dict:
    """
    Registers a user in Amazon Cognito, automatically confirms their account,
    and synchronizes their profile in the `usuarios` transactional table in Amazon RDS.
    """
    try:
        # 1. Initial registration in Cognito
        kwargs = {
            "ClientId": CLIENT_ID,
            "Username": email,
            "Password": password,
            "UserAttributes": [
                {"Name": "email", "Value": email},
                {"Name": "preferred_username", "Value": username},
                {"Name": "birthdate", "Value": birthdate},
                {"Name": "custom:country", "Value": str(country)},
                {"Name": "custom:state", "Value": str(state)},
            ],
        }
        secret_hash = get_secret_hash(email)
        if secret_hash:
            kwargs["SecretHash"] = secret_hash

        sign_up_res = COGNITO_CLIENT.sign_up(**kwargs)
        cognito_id = sign_up_res["UserSub"]

        # 2. Automatic confirmation in Cognito
        COGNITO_CLIENT.admin_confirm_sign_up(
            UserPoolId=USER_POOL_ID,
            Username=email,
        )

        # 3. Mark email as verified in Cognito
        COGNITO_CLIENT.admin_update_user_attributes(
            UserPoolId=USER_POOL_ID,
            Username=email,
            UserAttributes=[{"Name": "email_verified", "Value": "true"}],
        )

        print(f"Usuario {email} confirmado en Cognito. Sincronizando perfil en RDS...")

        # 4. Direct insertion into PostgreSQL (OLTP Users) — non-blocking if RDS is unavailable
        try:
            conn = psycopg2.connect(
                host=DB_HOST,
                database=DB_NAME,
                user=DB_USER,
                password=DB_PASS,
                connect_timeout=5,
            )
            try:
                with conn.cursor() as cur:
                    query = """
                        INSERT INTO usuarios (cognito_id, email, username, birthdate, country, state)
                        VALUES (%s, %s, %s, %s, %s, %s);
                    """
                    cur.execute(
                        query,
                        (cognito_id, email, username, birthdate, country, state),
                    )
                conn.commit()
                print(f"¡Usuario {email} guardado con éxito en la base de datos Users!")
            finally:
                conn.close()
        except Exception as db_err:
            print(f"[Advertencia RDS] No se pudo sincronizar perfil en PostgreSQL: {db_err}")

        return {"message": "Usuario registrado exitosamente"}

    except COGNITO_CLIENT.exceptions.UsernameExistsException:
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
    except COGNITO_CLIENT.exceptions.InvalidPasswordException:
        raise HTTPException(
            status_code=400,
            detail="La contraseña debe tener al menos 8 caracteres, una mayúscula, un número y un símbolo",
        )
    except Exception as e:
        print(f"Error en registro: {type(e).__name__}: {e}")
        raise HTTPException(status_code=400, detail=f"Error en el proceso de registro: {str(e)}")


def iniciar_sesion(email: str, password: str) -> dict:
    """
    Authenticates a user against Amazon Cognito via USER_PASSWORD_AUTH
    and returns the tokens along with their `cognito_id`.
    """
    try:
        kwargs = {
            "ClientId": CLIENT_ID,
            "AuthFlow": "USER_PASSWORD_AUTH",
            "AuthParameters": {
                "USERNAME": email,
                "PASSWORD": password,
            },
        }
        secret_hash = get_secret_hash(email)
        if secret_hash:
            kwargs["AuthParameters"]["SECRET_HASH"] = secret_hash

        response = COGNITO_CLIENT.initiate_auth(**kwargs)
        auth_result = response["AuthenticationResult"]

        user_info = COGNITO_CLIENT.get_user(AccessToken=auth_result["AccessToken"])
        auth_result["cognito_id"] = user_info["Username"]

        return auth_result

    except (
        COGNITO_CLIENT.exceptions.NotAuthorizedException,
        COGNITO_CLIENT.exceptions.UserNotFoundException,
    ):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    except Exception as e:
        print(f"Error en login: {type(e).__name__}: {e}")
        raise HTTPException(status_code=401, detail="Error al iniciar sesión")
