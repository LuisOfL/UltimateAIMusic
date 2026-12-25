"""
REST API entry point for the SealMusic Backend (FastAPI).

Exposes the main endpoints for:
- `/register`: User registration in Amazon Cognito and RDS PostgreSQL.
- `/login`: Sign-in and JWT token issuance.
- `/pipeline`: Educational song generation from a PDF and an MP3.
- `/api/v1/telemetria`: Real-time playback and interaction event ingestion.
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
    """Backend server health status."""
    return {"status": "ok"}


@app.post("/register")
async def register(user_data: dict):
    """Registers a new user in Cognito and synchronizes their profile in RDS."""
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
    """Authenticates user credentials and returns tokens and `cognito_id`."""
    return iniciar_sesion(user_data["email"], user_data["password"])


@app.post("/pipeline")
async def run_pipeline(
    pdf: UploadFile = File(...),
    song: UploadFile = File(...),
    idioma: str = Form("es"),
    cognito_id: str = Form(...),
):
    """Processes a PDF document and an MP3 track to generate an educational song."""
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
    """Records playback, like, dislike, and download events in RDS."""
    return procesar_e_insertar_metrica(data)
