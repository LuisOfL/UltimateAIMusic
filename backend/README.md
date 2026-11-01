# Backend — SealMusic AI API

Este directorio contiene el servicio backend de **SealMusic (EduSong)** construido con **FastAPI** y desplegado en **Docker / AWS**. Expone los endpoints para autenticación de usuarios, el pipeline de generación de canciones educativas con Inteligencia Artificial y la ingesta de telemetría en tiempo real.

---

## Estructura de Archivos

```text
backend/
├── main.py             # Punto de entrada FastAPI y definición de rutas HTTP
├── app.py              # Orquestador del pipeline end-to-end de generación musical
├── utils.py            # Funciones modulares de S3, PDF, Demucs, Whisper, Bedrock y XTTS v2
├── login.py            # Autenticación e identidad (Amazon Cognito + Amazon RDS Users)
├── telemetria.py       # Captura e inserción de eventos de reproducción en Amazon RDS
├── requirements.txt    # Dependencias de Python, PyTorch, Audio y AWS SDK
└── Dockerfile          # Imagen de contenedor (Python 3.11 + FFmpeg + compiladores)
```

---

## Endpoints Expuestos (`main.py`)

| Método | Ruta | Descripción | Módulo |
|---|---|---|---|
| `POST` | `/register` | Registra un usuario en **Amazon Cognito**, confirma su cuenta automáticamente y sincroniza su perfil en la tabla `usuarios` de **Amazon RDS**. | `login.py` |
| `POST` | `/login` | Autentica credenciales con Cognito (`USER_PASSWORD_AUTH`) y devuelve los tokens JWT junto con el `cognito_id`. | `login.py` |
| `POST` | `/pipeline` | Recibe un archivo `pdf`, una pista `song` (.mp3), el `idioma` y el `cognito_id`; ejecuta el pipeline generativo y devuelve una URL prefirmada (`output_url`). | `app.py` / `utils.py` |
| `POST` | `/api/v1/telemetria` | Registra eventos en tiempo real (`reproduccion`, `like`, `dislike`, `descarga`) en la base de datos transaccional `Interacciones`. | `telemetria.py` |

---

## Flujo del Pipeline de IA (`app.py` + `utils.py`)

1. **Subida de insumos (`subir_archivos`)**: Almacena el PDF y el MP3 de referencia en `s3://music-project-ia/inputs/`.
2. **Extracción de texto (`extraer_texto_pdf_s3`)**: Descarga el PDF desde S3 y extrae el texto de todas sus páginas con `pdfplumber`.
3. **Separación de pistas (`separar_y_subir_audio`)**: Ejecuta **Demucs** (`--two-stems=vocals`) para aislar `vocals.mp3` y `no_vocals.mp3`, convirtiendo a MP3 de 192 kbps con `ffmpeg`.
4. **Transcripción temporal (`transcribir_audio_s3`)**: Transcribe la pista vocal con **OpenAI Whisper**, obteniendo tanto el texto completo como los segmentos con timestamps (`start` / `end`).
5. **Generación de letra (`llamar_qwen`)**: Invoca **AWS Bedrock** (`google.gemma-3-12b-it` vía Converse API) con un prompt restrictivo que transforma los conceptos del PDF en versos ajustados al número de líneas de la canción original, guardando la letra en `letras/<cancion>_letra.txt`.
6. **Clonación de voz y mezcla (`generar_y_mezclar_tts_s3`)**: Clona la voz del cantante original línea por línea con **Coqui TTS (XTTS v2)** y la superpone (`pydub`) sobre la pista instrumental en los milisegundos exactos detectados por Whisper.
7. **Entrega y catálogo (`genera_url`, `agregar_registro_csv_s3`)**: Genera una URL prefirmada de S3 (válida por 1 hora) y añade el registro (`ruta_s3`, `ruta_letra`, `cognito_id`) en `DataLakeCanciones/option_one.csv`.

---

## Ejecución Local y con Docker

### Ejecución local
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Construcción y ejecución con Docker
```bash
cd backend
docker build -t sealmusic-backend .
docker run -p 8080:8080 \
  -e AWS_ACCESS_KEY_ID=tu_access_key \
  -e AWS_SECRET_ACCESS_KEY=tu_secret_key \
  sealmusic-backend
```

