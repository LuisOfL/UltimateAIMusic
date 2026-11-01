# Backend — SealMusic AI API

This directory contains the backend service for **SealMusic (EduSong)** built with **FastAPI** and deployed on **Docker / AWS**. It exposes REST endpoints for user authentication, the generative AI educational music creation pipeline, and real-time telemetry ingestion.

---

## File Structure

```text
backend/
├── main.py             # FastAPI entry point and HTTP route definitions
├── app.py              # End-to-end music generation pipeline orchestrator
├── utils.py            # Modular helper functions for S3, PDF, Demucs, Whisper, Bedrock, and XTTS v2
├── login.py            # Authentication & identity management (Amazon Cognito + Amazon RDS Users)
├── telemetria.py       # Playback & reaction event ingestion into Amazon RDS (Interacciones)
├── requirements.txt    # Python dependencies (FastAPI, PyTorch, audio processing, AWS SDK)
└── Dockerfile          # Container image definition (Python 3.11 + FFmpeg + build tools)
```

---

## Exposed Endpoints (`main.py`)

| Method | Route | Description | Module |
|---|---|---|---|
| `POST` | `/register` | Signs up a user in **Amazon Cognito**, auto-confirms the account, and synchronizes the user profile into the `usuarios` table in **Amazon RDS**. | `login.py` |
| `POST` | `/login` | Authenticates user credentials with Cognito (`USER_PASSWORD_AUTH`) and returns JWT tokens along with the `cognito_id`. | `login.py` |
| `POST` | `/pipeline` | Receives a `pdf` file, a reference audio track `song` (.mp3), `idioma` (language code), and `cognito_id`; runs the full generative pipeline and returns a presigned download URL (`output_url`). | `app.py` / `utils.py` |
| `POST` | `/api/v1/telemetria` | Records real-time telemetry events (`playback`, `like`, `dislike`, `download`) in the transactional `Interacciones` database. | `telemetria.py` |

---

## Generative AI Pipeline Flow (`app.py` + `utils.py`)

1. **Upload Input Files (`subir_archivos`)**: Stores the context PDF and reference MP3 in `s3://music-project-ia/inputs/`.
2. **Text Extraction (`extraer_texto_pdf_s3`)**: Downloads the PDF from S3 and extracts text across all pages using `pdfplumber`.
3. **Track Separation (`separar_y_subir_audio`)**: Runs **Demucs** (`--two-stems=vocals`) to isolate `vocals.mp3` and `no_vocals.mp3`, converting audio to 192 kbps MP3 via `ffmpeg`.
4. **Timestamped Transcription (`transcribir_audio_s3`)**: Transcribes the vocal track using **OpenAI Whisper**, extracting both full text and timestamped segments (`start` / `end`).
5. **Lyrics Generation (`llamar_qwen`)**: Prompts **AWS Bedrock** (`google.gemma-3-12b-it` via Converse API) using a restrictive anti-hallucination prompt that turns PDF concepts into lyrics matching the original song's line count, saving the output to `letras/<song>_letra.txt`.
6. **Voice Cloning & Mixing (`generar_y_mezclar_tts_s3`)**: Clones the singer's voice line-by-line using **Coqui TTS (XTTS v2)** and overlays it (`pydub`) onto the instrumental track at the exact timestamps detected by Whisper.
7. **Delivery & Data Lake Ingestion (`genera_url`, `agregar_registro_csv_s3`)**: Generates an Amazon S3 presigned URL (valid for 1 hour) and logs the record (`ruta_s3`, `ruta_letra`, `cognito_id`) into `DataLakeCanciones/option_one.csv`.

---

## Local & Docker Execution

### Local Development
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Docker Build & Run
```bash
cd backend
docker build -t sealmusic-backend .
docker run -p 8080:8080 \
  -e AWS_ACCESS_KEY_ID=your_access_key \
  -e AWS_SECRET_ACCESS_KEY=your_secret_key \
  -e AWS_DEFAULT_REGION=us-east-2 \
  sealmusic-backend
```
