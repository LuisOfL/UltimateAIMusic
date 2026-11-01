# Containerized Deployment & Distributed TTS Workers (`backend/Distributed/`)

This directory contains the containerized (**Docker**) release of the backend as well as the **Distributed TTS Worker microservice** (`final.py`), designed to parallelize voice synthesis using **Coqui TTS (`XTTS v2`)** across multiple local network nodes or cloud EC2 instances.

---

## Directory Structure

| File | Purpose |
| :--- | :--- |
| `Dockerfile` | Image based on `python:3.11-slim` with `ffmpeg`, `gcc/g++` build compilers, persistent model cache paths (`TORCH_HOME`, `TTS_HOME`), and a `uvicorn` entry point on port `8080`. |
| `final.py` | **Distributed TTS Worker Microservice (`TTS Worker`)**: Loads `xtts_v2` into memory once at startup and exposes `POST /generar_lineas` and `GET /health` to synthesize batches of lyric lines in parallel using Base64-encoded audio. |
| `main.py` | FastAPI orchestration server for containerized environments (`/register`, `/login`, `/pipeline`, `/api/v1/telemetria`). |
| `app.py` | Pipeline orchestrator (S3 upload, PDF extraction, Demucs separation, Whisper transcription, Bedrock lyrics, S3 lyric `.txt` upload, TTS overlay, and control CSV logging in `DataLakeCanciones/option_one.csv`). |
| `utils.py` | Auxiliary functions interfacing with AWS S3, Bedrock (`google.gemma-3-12b-it`), Demucs, Whisper, and Coqui TTS. |
| `login.py` | Authentication service with Amazon Cognito and Amazon RDS (`Users`). |
| `telemetria.py` | Playback and reaction telemetry ingestion service connected to the `Interacciones` database. |
| `requirements.txt` | Python dependencies required to build and run the Docker image. |

---

## Running with Docker

```bash
cd backend/Distributed
docker build -t sealmusic-backend .
docker run -p 8080:8080 \
  -e AWS_ACCESS_KEY_ID=your_access_key \
  -e AWS_SECRET_ACCESS_KEY=your_secret_key \
  -e AWS_DEFAULT_REGION=us-east-2 \
  sealmusic-backend
```

---

## Running Distributed TTS Workers (`final.py`)

To accelerate voice generation across worker nodes in a cluster:

```bash
pip install fastapi uvicorn TTS pydub
uvicorn final:app --host 0.0.0.0 --port 8001
```

Each worker exposes:
- `POST /generar_lineas`: Receives a list of lines (`index`, `text`, `start_ms`), language, and reference audio in `voice_b64`, returning synthesized audio clips encoded in `audio_b64`.
- `GET /health`: Health-check endpoint (`{"status": "ok"}`).
