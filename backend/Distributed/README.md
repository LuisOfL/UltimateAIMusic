# Despliegue Contenerizado y Workers TTS Distribuidos (`backend/Distributed/`)

Este subdirectorio contiene la versión contenerizada (**Docker**) del backend y el microservicio **Worker de TTS distribuido** (`final.py`) diseñado para paralelizar la síntesis vocal con **Coqui TTS (`XTTS v2`)** a través de múltiples nodos en red local o instancias EC2.

---

## Estructura del Directorio

| Archivo | Propósito |
| :--- | :--- |
| `Dockerfile` | Imagen basada en `python:3.11-slim` con `ffmpeg`, compiladores `gcc/g++`, caché persistente para modelos (`TORCH_HOME`, `TTS_HOME`) y servidor `uvicorn` en el puerto `8080`. |
| `final.py` | **Microservicio Worker de TTS (`TTS Worker`)**: Carga `xtts_v2` en memoria una sola vez al iniciar y expone `POST /generar_lineas` y `GET /health` para sintetizar lotes de líneas en paralelo recibiendo y devolviendo audio en Base64. |
| `main.py` | Servidor FastAPI orquestador para el entorno contenerizado (`/register`, `/login`, `/pipeline`, `/api/v1/telemetria`). |
| `app.py` | Orquestador del pipeline generativo (subida a S3, extracción de PDF, Demucs, Whisper, Bedrock, subida de letra `.txt`, mezcla TTS y registro en `DataLakeCanciones/option_one.csv`). |
| `utils.py` | Funciones auxiliares de integración con AWS S3, Bedrock (`google.gemma-3-12b-it`), Demucs, Whisper y Coqui TTS. |
| `login.py` | Módulo de autenticación con Amazon Cognito y persistencia en Amazon RDS (`Users`). |
| `telemetria.py` | Ingesta de eventos de telemetría hacia la base de datos `Interacciones`. |
| `requirements.txt` | Dependencias de Python para la construcción de la imagen Docker. |

---

## Ejecución con Docker

```bash
cd backend/Distributed
docker build -t sealmusic-backend .
docker run -p 8080:8080 \
  -e AWS_ACCESS_KEY_ID=tu_access_key \
  -e AWS_SECRET_ACCESS_KEY=tu_secret_key \
  -e AWS_DEFAULT_REGION=us-east-2 \
  sealmusic-backend
```

---

## Ejecución del Worker Distribuido de TTS (`final.py`)

Para acelerar la generación vocal repartiendo las líneas entre varios nodos:

```bash
pip install fastapi uvicorn TTS pydub
uvicorn final:app --host 0.0.0.0 --port 8001
```

Cada nodo expone:
- `POST /generar_lineas`: Recibe un lote de líneas (`index`, `text`, `start_ms`), el idioma y el audio de referencia en `voice_b64`, y devuelve cada línea sintetizada en `audio_b64`.
- `GET /health`: Endpoint de verificación de estado (`{"status": "ok"}`).

