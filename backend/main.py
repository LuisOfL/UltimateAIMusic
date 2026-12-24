"""
Punto de entrada de la API REST del Backend de SealMusic (FastAPI).

Expone los endpoints principales para:
- `/register`: Registro de usuarios en Amazon Cognito y RDS PostgreSQL.
- `/login`: Inicio de sesión y emisión de tokens JWT.
- `/pipeline`: Generación de canciones educativas a partir de un PDF y un MP3.
- `/api/v1/telemetria`: Ingesta de eventos de interacción y reproducción en tiempo real.
"""

import os
import shutil
import uuid

from fastapi import FastAPI, File, Form, UploadFile

from app import pipeline
from config import require_env
from login import iniciar_sesion, registrar_usuario
from telemetria import PayloadTelemetria, procesar_e_insertar_metrica

DEFAULT_S3_BUCKET = require_env("S3_BUCKET_NAME")

app = FastAPI(
    title="SealMusic AI Backend",
    description="API para autenticación, generación musical con IA y telemetría analítica.",
    version="1.0.0",
)


@app.get("/health")
async def health():
    """Estado del servidor backend."""
    return {"status": "ok"}


@app.post("/register")
async def register(user_data: dict):
    """Registra un nuevo usuario en Cognito y sincroniza su perfil en RDS."""
    return registrar_usuario(
        email=user_data["email"],
        password=user_data["password"],
        username=user_data["username"],
        birthdate=user_data["birthdate"],
        country=user_data["country"],
        state=user_data["state"],
    )


@app.post("/login")
async def login(user_data: dict):
    """Autentica las credenciales del usuario y retorna los tokens y `cognito_id`."""
    return iniciar_sesion(user_data["email"], user_data["password"])


@app.post("/pipeline")
async def run_pipeline(
    pdf: UploadFile = File(...),
    song: UploadFile = File(...),
    idioma: str = Form("es"),
    cognito_id: str = Form(...),
):
    """Procesa un documento PDF y una pista MP3 para generar una canción educativa."""
    temp_pdf = f"temp_{uuid.uuid4()}_{pdf.filename}"
    temp_song = f"temp_{uuid.uuid4()}_{song.filename}"

    try:
        with open(temp_pdf, "wb") as buffer:
            shutil.copyfileobj(pdf.file, buffer)

        with open(temp_song, "wb") as buffer:
            shutil.copyfileobj(song.file, buffer)

        url_publica = pipeline(
            bucket_name=DEFAULT_S3_BUCKET,
            idioma=idioma,
            pdf_local=temp_pdf,
            song_local=temp_song,
            cognito_id=cognito_id,
        )

        return {"output_url": url_publica}
    finally:
        if os.path.exists(temp_pdf):
            os.remove(temp_pdf)
        if os.path.exists(temp_song):
            os.remove(temp_song)


@app.post("/api/v1/telemetria")
async def registrar_telemetria(data: PayloadTelemetria):
    """Registra eventos de reproducción, likes, dislikes y descargas en RDS."""
    return procesar_e_insertar_metrica(data)
