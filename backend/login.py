"""
Servicio de autenticación y gestión de usuarios (Amazon Cognito + Amazon RDS PostgreSQL).
"""

import base64
import hashlib
import hmac
import os

import boto3
from fastapi import HTTPException
import psycopg2

# ── Configuración de Amazon Cognito ──────────────────────────────────────────
AWS_REGION = os.environ.get("AWS_REGION", "us-east-2")
COGNITO_CLIENT = boto3.client("cognito-idp", region_name=AWS_REGION)
CLIENT_ID = os.environ.get("COGNITO_CLIENT_ID", "7u2c6fkvotf6enh7hhftsstu1b")
CLIENT_SECRET = os.environ.get("COGNITO_CLIENT_SECRET", "1lqkfh08csgocf76pnf9*************")
USER_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "us-east-2_8yKinp7Md")

# ── Configuración de Amazon RDS (PostgreSQL - OLTP Users) ────────────────────
DB_HOST = os.environ.get("DB_HOST", "seal-users.c180so2u4aci.us-east-2.rds.amazonaws.com")
DB_NAME = os.environ.get("DB_USERS_NAME", "Users")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASSWORD", "Nomelase123+")


def get_secret_hash(username: str) -> str | None:
    """Calcula el firma HMAC-SHA256 requerida por clientes de Cognito con Client Secret."""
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
    Registra un usuario en Amazon Cognito, confirma su cuenta automáticamente
    y sincroniza su perfil en la tabla transaccional `usuarios` de Amazon RDS.
    """
    try:
        # 1. Registro inicial en Cognito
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

        # 2. Confirmación automática en Cognito
        COGNITO_CLIENT.admin_confirm_sign_up(
            UserPoolId=USER_POOL_ID,
            Username=email,
        )

        # 3. Marcar email como verificado en Cognito
        COGNITO_CLIENT.admin_update_user_attributes(
            UserPoolId=USER_POOL_ID,
            Username=email,
            UserAttributes=[{"Name": "email_verified", "Value": "true"}],
        )

        print(f"Usuario {email} confirmado en Cognito. Sincronizando perfil en RDS...")

        # 4. Inserción directa en PostgreSQL (OLTP Users)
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
        finally:
            conn.close()

        print(f"¡Usuario {email} guardado con éxito en la base de datos Users!")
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
    Autentica un usuario contra Amazon Cognito mediante USER_PASSWORD_AUTH
    y retorna los tokens junto con su `cognito_id`.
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
