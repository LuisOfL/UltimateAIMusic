# AI Song Creation Views (`fronted/views/add/`)

This module captures study context and audio files from the student and submits them to the backend generative AI pipeline (`POST /pipeline`).

---

## Module Files

| File | Flet Route | Description |
| :--- | :--- | :--- |
| `add_selection.py` | `/add_options` | Intermediate mode selection screen presenting interactive cards for each of the 3 song creation modes. |
| `add_song.py` | `/add` | **Classic Mode (PDF + MP3)**: Allows selecting a `.pdf` notes file and reference `.mp3` via `ft.FilePicker`, calls the `/pipeline` endpoint, and streams the output song from S3. |
| `add_text.py` | `/add_text` | **Free Text Mode**: Allows writing or pasting summary notes directly alongside the desired musical genre. |
| `add_voice.py` | `/add_voice` | **Your Own Voice Mode**: UI to record or upload the student's voice sample to clone their vocal timbre using **XTTS v2**. |

---

## Backend Integration Workflow (`add_song.py`)

1. The user selects a `.pdf` document and a reference `.mp3` track from their local filesystem.
2. Clicking **"Generate Song with AI"** displays an indeterminate loading indicator (`ft.ProgressRing`) while sending a `POST http://127.0.0.1:8000/pipeline` request with both files as `multipart/form-data`.
3. When the backend completes the pipeline (PDF → Demucs → Whisper → Bedrock Gemma 3 → XTTS v2 → S3), it returns the S3 `bucket` and `key` for the synthesized song (`outputs/cancion_final.wav` / `.mp3`).
4. The client automatically downloads the audio file from Amazon S3 to a local cache directory and notifies the student that their educational song is ready to play.
