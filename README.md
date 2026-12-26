# SealMusic (EduSong) — AI Educational Music Platform

**SealMusic** is an end-to-end **AI music generation platform** that transforms dense academic study notes (**PDF**) into **sung educational songs** that follow the rhythm, melody, and exact instrumental backing track of any reference song (**MP3**) chosen by the user.

Instead of speaking text robotically over background music, SealMusic orchestrates a multimodal AI pipeline (**Demucs + OpenAI Whisper + AWS Bedrock + ACE-Step 1.5**) optimized to run singing synthesis locally on consumer hardware (**NVIDIA RTX 4050, 6 GB VRAM**), paired with a **Flet** desktop/web client, a **FastAPI** backend, **AWS cloud services**, and a full **PostgreSQL Data Warehouse (OLAP)**.

> [Open full technical report (PDF)](readme_rss/readme.pdf)

---

## 1. Getting Started (How to Run the Application)

### Prerequisites
- **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/) (recommended for fast isolated environments).
- **NVIDIA GPU with CUDA** (tested on **RTX 4050 Laptop GPU — 6 GB VRAM**) for local singing synthesis with ACE-Step 1.5.
- **FFmpeg** available in `PATH` (or inside `backend/.venv/Scripts/ffmpeg.exe`).
- **AWS Credentials** configured locally (`aws configure`) with access to **S3**, **Cognito**, **Bedrock**, and **Secrets Manager**.

### Configuration & Secrets
No secrets are hardcoded in the repository. On startup, [`backend/config.py`](backend/config.py) loads configuration in this priority order:
1. System / container environment variables.
2. Local `backend/.env` file (ignored by Git).
3. **AWS Secrets Manager** secret `sealmusic/backend/env` (`us-east-2`), which stores Cognito IDs/secret, S3 bucket, Bedrock settings, RDS parameters, and ACE-Step configuration.

### Running the Backend (`:8080`)
```powershell
# 1. Create virtual environment (Python 3.11) and install dependencies
uv venv backend\.venv --python 3.11
uv pip install -r backend\requirements.txt --python backend\.venv\Scripts\python.exe

# 2. Start the FastAPI server
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8080
```
- Health check: `GET http://127.0.0.1:8080/health` → `{"status": "ok"}`.
- **Automatic ACE-Step 1.5 Worker:** When `POST /pipeline` is called, the backend automatically starts [`backend/start_acestep_4050.ps1`](backend/start_acestep_4050.ps1) in the background (cloning and syncing `ACE-Step-1.5` in an isolated CUDA environment with 6 GB VRAM optimizations on first run). You can also launch it manually beforehand if you want to pre-warm the model.

### Running the Frontend (Flet)
```powershell
python frontend\main.py
```
The frontend connects to the backend at `http://127.0.0.1:8080`.

---

## 2. How the AI Pipeline Works

When a user uploads a **PDF** and a **reference MP3**, `POST /pipeline` executes an 8-stage multimodal cascade orchestrated by [`backend/app.py`](backend/app.py) and [`backend/utils.py`](backend/utils.py):

```mermaid
flowchart LR
    In["PDF + Base MP3"] --> S3In["1. S3 Upload (inputs/)"]
    S3In --> PDF["2. pdfplumber (Text Extraction)"]
    S3In --> Dem1["3. Demucs htdemucs (S3 Cache) -> vocals & no_vocals"]
    Dem1 --> Whi["4. OpenAI Whisper (Timestamps & Line Count)"]
    PDF --> Bed["5. AWS Bedrock (Gemma 3 12B) -> Educational Lyrics"]
    Whi --> Bed
    Dem1 --> Pitch["5b. torchaudio F0 + FFT Octave Correction (male / female / duet)"]
    Bed --> ACE["6. ACE-Step 1.5 (cover: src_audio + ref_audio) on RTX 4050"]
    Pitch --> ACE
    ACE --> Dem2["6b. Demucs (Isolate Sung Vocals) + pydub Mix onto Original no_vocals.mp3"]
    Dem2 --> Out["7-8. S3 outputs/ + SigV4 Presigned URL + Data Lake CSV"]
```

### Stage-by-Stage Breakdown
1. **Upload to S3 (`subir_archivos`):** Stores the raw PDF (`inputs/pdfs/`) and original MP3 (`inputs/songs/`) in Amazon S3.
2. **PDF Text Extraction (`extraer_texto_pdf_s3`):** Extracts plain text page by page using `pdfplumber`.
3. **Source Separation + S3 Cache (`separar_y_subir_audio`):** Checks S3 via `head_object`; if `results/<song>/vocals.mp3` and `no_vocals.mp3` already exist, skips separation. Otherwise runs **Demucs (`htdemucs --two-stems=vocals`)**, converts to 192k MP3 via `ffmpeg`, and uploads both stems.
4. **Temporal Alignment (`transcribir_audio_s3`):** Runs **OpenAI Whisper** (`tiny`) on `vocals.mp3` and groups short consecutive phrases (`_agrupar_segmentos`) to determine the rhythmic line count and target song duration.
5. **Grounded Lyrics Generation (`llamar_qwen`):** Calls **AWS Bedrock (Converse API — `google.gemma-3-12b-it`)** with a strict grounding prompt that writes educational lyrics **strictly** from the PDF content, matching the original song's cadence, and saves the `.txt` file to S3 (`letras/`).
6. **Vocal Profile Detection (`_detectar_perfil_vocal`):** Analyzes the original `vocals.mp3` fundamental frequency ($F_0$) using `torchaudio.functional.detect_pitch_frequency` with FFT octave correction and percentiles (`p25`, median, `p75`) to classify `male`, `female`, or `duet` and tag lyric blocks accordingly.
7. **Singing Synthesis & Original Backing Track Mix (`generar_y_mezclar_tts_s3`):**
   - Sends a `cover` task to **ACE-Step 1.5 (`acestep-v15-turbo`, 8 diffusion steps, `offload_to_cpu=true`, CPU tiled VAE decode)** passing `src_audio` (original song for rhythm/melody), `ref_audio` (`vocals.mp3` for singer timbre), `lyrics`, and `caption`.
   - Runs a second **Demucs** pass (`_extraer_solo_voz_acestep`) on ACE-Step's output to isolate only the newly sung vocals.
   - Overlays those sung vocals onto the **exact original `no_vocals.mp3`** instrumental track using `pydub` + `ffmpeg`, normalizes to 44.1 kHz stereo (192k MP3), and uploads to `outputs/<song>.mp3`.
8. **Secure Delivery & Data Lake (`genera_url`, `agregar_registro_csv_s3`):** Signs a temporary **SigV4 presigned URL (1 hour)** so the private S3 bucket never needs public access, and appends the record to `DataLakeCanciones/option_one.csv`.

---

## 3. Backend & Frontend Architecture

### Repository Structure
```text
UltimateAIMusic/
├── backend/                  # FastAPI API, AWS Secrets Manager loader, Cognito, Telemetry & AI Pipeline
│   ├── main.py               # REST endpoints (/register, /login, /pipeline, /api/v1/telemetria, /health)
│   ├── app.py                # End-to-end song generation orchestrator
│   ├── utils.py              # S3, pdfplumber, Demucs, Whisper, Bedrock, Pitch, ACE-Step 1.5 & pydub
│   ├── config.py             # Centralized env + AWS Secrets Manager loader (zero hardcoded secrets)
│   ├── login.py              # Amazon Cognito auth (USER_PASSWORD_AUTH + SECRET_HASH) + RDS sync
│   ├── telemetria.py         # Real-time playback/reaction telemetry ingestion into RDS
│   ├── start_acestep_4050.ps1# Auto-setup & launcher for ACE-Step 1.5 tuned for 6 GB VRAM
│   └── Dockerfile            # Python 3.11 container definition
├── frontend/                 # Multi-view Flet client application (Desktop / Web)
│   ├── main.py               # Route controller & theme setup
│   ├── theme.py              # Dark purple/slate design tokens
│   └── views/
│       ├── add/              # Song creation flows (PDF+MP3 -> POST /pipeline)
│       ├── login/            # Cognito Sign-In, Registration & Profile views
│       ├── menu/             # Home Feed, Audio Player with Telemetry, Topbar, Navbar & Splash
│       └── options/          # Creation hub & settings
├── DWH/                      # PostgreSQL Data Warehouse (OLTP -> Staging -> OLAP Constellation)
│   └── models/               # Exported local NLP classifiers (.joblib)
├── DataAnalytics/            # Friction anomaly detection (Z-Score) & 24h retention scoring notebooks
├── modelosML/                # AI pipeline prototyping notebooks & sample audio
└── readme_rss/               # Technical report PDF & architecture assets
```

### Backend Endpoints ([`backend/main.py`](backend/main.py))
| Method & Route | Handler | Purpose |
|---|---|---|
| `POST /register` | `login.registrar_usuario` | Registers & confirms user in Cognito (`SECRET_HASH`), syncs profile to RDS `Users` (non-blocking fallback) |
| `POST /login` | `login.iniciar_sesion` | Authenticates via Cognito `USER_PASSWORD_AUTH` and returns JWT tokens + `cognito_id` |
| `POST /pipeline` | `app.pipeline` | Runs the full PDF + MP3 → sung educational MP3 pipeline and returns a presigned S3 URL |
| `POST /api/v1/telemetria` | `telemetria.procesar_e_insertar_metrica` | Logs plays, likes, dislikes, downloads, and listen time into RDS `Interacciones` |
| `GET /health` | `main.health` | Liveness check (`{"status": "ok"}`) |

### Frontend ([`frontend/`](frontend/README.md))
Built with **Flet** (`httpx` async/sync client), persisting session state (`cognito_id`, `access_token`, `username`, `email`) in `page.client_storage` and communicating directly with FastAPI on port `8080`.

---

## 4. Database & Data Warehouse Architecture (`DWH/`)

SealMusic separates transactional workloads (**OLTP**) from analytical reporting (**OLAP**) across dedicated PostgreSQL schemas inside [`DWH/`](DWH/README.md):

```mermaid
flowchart LR
    subgraph OLTP["Transactional Layer (OLTP & S3)"]
        U_RAW[("RDS: Users (usuarios)")]
        S3_DL[("S3 Data Lake (option_one.csv + lyrics)")]
        INT_RAW[("RDS: Interacciones (fecha, dispositivo, interacciones)")]
    end

    subgraph STG["Standardized Staging"]
        U_ETL[("RDS: UsersETL (ubicacion, usuario)")]
        C_ETL[("RDS: CancionETL (cancion)")]
    end

    subgraph OLAP["OLAP Data Warehouse (OLAP_Operations)"]
        DIMS["6 Dimensions: dim_ubicacion, dim_usuario, dim_cancion, dim_dispositivo, dim_fecha_hora, dim_escenario"]
        FACTS["4 Fact Tables: hechos_interacciones, hechos_adquisicion, hechos_simulaciones, hechos_data_quality"]
        DM["3 Data Marts (Materialized Views): dm_rendimiento_contenido, dm_adquisicion_usuarios, dm_simulaciones_estrategicas"]
    end

    U_RAW -->|ETLUsuarios.py + RapidFuzz| U_ETL
    S3_DL -->|ETLCancion.py + TF-IDF/SVM| C_ETL
    U_ETL -->|ELTOlap.py| DIMS
    C_ETL -->|ELTOlap.py| DIMS
    INT_RAW -->|COPY + UNLOGGED + dblink| FACTS
    DIMS --> FACTS --> DM
```

### Key Data Engineering Highlights
- **Geographic Fuzzy Matching (`ETLUsuarios.py`):** Uses `RapidFuzz` + `pycountry` to standardize noisy country/state entries across 190+ countries.
- **Lightweight Local NLP Classifiers (`entrenar_modelo.py`, `ETLCancion.py`):** Trains and exports `TF-IDF + LogisticRegression / LinearSVC` artifacts (`DWH/models/*.joblib`) to classify song genre and academic topic in milliseconds on CPU without LLM API costs.
- **High-Throughput OLAP Loading (`ELTOlap.py`):** Uses PostgreSQL `COPY`, `UNLOGGED` staging tables, and parallel `dblink` queries to load millions of synthetic rows (`seed_data.py` / `seed_data2.py`) into the constellation schema while routing invalid rows to `hechos_data_quality`.
- **Graph Recommendations & Analytics:** Includes graph schema DDL (`DWH/Recomendaciones.sql`) and friction/retention notebooks (`DataAnalytics/`).

---

## 5. AWS Services (Active vs. Inactive / Cost-Optimized)

To avoid burning AWS credits on always-on fixed instances (**FinOps**), SealMusic keeps **serverless / pay-per-use** services active while decommissioning fixed-cost databases and cloud GPU compute during local development:

| AWS Service | Status | Region / Resource | Role in SealMusic |
|---|---|---|---|
| **AWS Secrets Manager** | Active | `us-east-2` (`sealmusic/backend/env`) | Encrypted KMS storage for all backend credentials and environment variables |
| **Amazon Cognito** | Active | `us-east-2` (User Pool + App Client) | User registration, auto-confirmation, JWT auth with HMAC-SHA256 `SECRET_HASH` |
| **Amazon S3** | Active | `us-east-2` (`music-project-ia`) | Private Data Lake (`inputs/`, `results/`, `letras/`, `outputs/`, CSV catalog) + SigV4 presigned URLs |
| **AWS Bedrock** | Active | `us-east-1` (`google.gemma-3-12b-it`) | Grounded educational lyrics generation via Converse API |
| **Amazon RDS (PostgreSQL)** | Inactive *(decommissioned to save credits)* | `us-east-2` (`Users`, `Interacciones`, `UsersETL`, `CancionETL`, `OLAP_Operations`) | Transactional profiles, real-time telemetry star schema, and OLAP Data Warehouse (`login.py` degrades gracefully when offline) |
| **Amazon ECS / EC2 GPU** | Inactive *(replaced locally by RTX 4050)* | Containerized via `backend/Dockerfile` | Production hosting for FastAPI + GPU audio workers |
| **Amazon SageMaker / Redshift ML** | Theoretical *(analytics roadmap)* | Analytics layer | Large-scale churn/propensity modeling over the historical DWH |

```mermaid
flowchart LR
    Local["Local FastAPI (:8080) + RTX 4050 (ACE-Step 1.5)"]

    subgraph Active["Active AWS Services (Pay-per-use)"]
        SM["AWS Secrets Manager"]
        Cog["Amazon Cognito"]
        S3["Amazon S3 (Data Lake + SigV4)"]
        Bed["AWS Bedrock (Gemma 3 12B)"]
    end

    subgraph Inactive["Inactive / Cost-Optimized AWS Services"]
        RDS["Amazon RDS PostgreSQL (Users, Interacciones, OLAP)"]
        ECS["Amazon ECS / EC2 GPU (Dockerfile)"]
    end

    Local --> SM
    Local --> Cog
    Local --> S3
    Local --> Bed
    Local -.->|"Non-blocking fallback / paused"| RDS
    ECS -.->|"Production deployment target"| Local
```

---

*SealMusic — LuisMData*
