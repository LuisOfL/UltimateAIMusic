"""
Servicio worker de TTS.

Este mismo archivo se despliega SIN CAMBIOS en las 3 computadoras de la red
local. Cada worker recibe un lote de líneas (texto + tiempo de inicio),
genera el audio con TTS (usando la voz de referencia enviada) y devuelve
el resultado en base64. No sube nada a S3 ni conoce el instrumental: solo
genera voz. El orquestador (utils.py -> generar_y_mezclar_tts_s3_distribuido)
es quien mezcla y sube el resultado final.

Cómo correrlo en cada computadora:

    pip install fastapi uvicorn TTS pydub

    uvicorn worker_tts_service:app --host 0.0.0.0 --port 8001

Asegúrate de que el puerto 8001 esté abierto en el firewall de cada
computadora dentro de la red local, y de anotar la IP de cada una para
configurarlas en utils.WORKERS_TTS, ej:

    WORKERS_TTS = [
        "http://192.168.1.101:8001/generar_lineas",
        "http://192.168.1.102:8001/generar_lineas",
        "http://192.168.1.103:8001/generar_lineas",
    ]
"""

import base64
import os
import tempfile
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel
from TTS.api import TTS

app = FastAPI(title="TTS Worker")

# El modelo se carga UNA sola vez al iniciar el servicio (no por request),
# para que cada línea se genere rápido.
print("Cargando modelo TTS, esto puede tardar un momento...")
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
print("Modelo TTS listo. Worker escuchando peticiones.")


class Linea(BaseModel):
    index: int
    text: str
    start_ms: int


class TTSRequest(BaseModel):
    lines: List[Linea]
    language: str
    voice_b64: str  # audio de referencia (voz) codificado en base64


class LineaResultado(BaseModel):
    index: int
    start_ms: int
    audio_b64: Optional[str] = None
    error: Optional[str] = None


class TTSResponse(BaseModel):
    results: List[LineaResultado]


@app.post("/generar_lineas", response_model=TTSResponse)
def generar_lineas(payload: TTSRequest):
    resultados: List[LineaResultado] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        # Guardamos la voz de referencia una sola vez para todo el lote
        voice_path = os.path.join(tmpdir, "voice.mp3")
        with open(voice_path, "wb") as f:
            f.write(base64.b64decode(payload.voice_b64))

        for linea in payload.lines:
            wav_path = os.path.join(tmpdir, f"line_{linea.index}.wav")
            try:
                tts.tts_to_file(
                    text=linea.text,
                    speaker_wav=voice_path,
                    language=payload.language,
                    file_path=wav_path,
                )
                with open(wav_path, "rb") as f:
                    audio_b64 = base64.b64encode(f.read()).decode("utf-8")

                resultados.append(
                    LineaResultado(
                        index=linea.index,
                        start_ms=linea.start_ms,
                        audio_b64=audio_b64,
                    )
                )
            except Exception as e:
                resultados.append(
                    LineaResultado(
                        index=linea.index,
                        start_ms=linea.start_ms,
                        error=str(e),
                    )
                )

    return TTSResponse(results=resultados)


@app.get("/health")
def health():
    return {"status": "ok"}