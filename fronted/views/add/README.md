# Vistas de Creación de Canciones con IA (`fronted/views/add/`)

Módulo encargado de capturar el material de estudio del usuario y enviarlo al pipeline generativo del backend (`POST /pipeline`).

---

## Archivos del Módulo

| Archivo | Ruta Flet | Descripción |
| :--- | :--- | :--- |
| `add_selection.py` | `/add_options` | Pantalla intermedia con tarjetas interactivas para elegir entre las 3 modalidades de creación de canciones educativas. |
| `add_song.py` | `/add` | **Modalidad Clásica (PDF + MP3)**: Permite seleccionar un archivo `.pdf` con apuntes y una pista `.mp3` mediante `ft.FilePicker`, invoca el endpoint `/pipeline` y descarga la canción generada desde S3. |
| `add_text.py` | `/add_text` | **Modalidad Texto Libre**: Permite redactar o pegar directamente un tema o resumen de estudio junto con el género musical deseado. |
| `add_voice.py` | `/add_voice` | **Modalidad Tu Propia Voz**: Interfaz para subir o grabar muestras de voz del propio estudiante para clonar su timbre mediante **XTTS v2**. |

---

## Flujo de Integración con el Backend (`add_song.py`)

1. El usuario selecciona un documento `.pdf` y un archivo de audio `.mp3` desde su sistema local.
2. Al presionar **"Generar Canción con IA"**, se muestra un indicador de progreso (`ft.ProgressRing`) mientras se realiza una petición `POST http://127.0.0.1:8000/pipeline` enviando ambos archivos como `multipart/form-data`.
3. Cuando el backend finaliza el pipeline (PDF → Demucs → Whisper → Bedrock Gemma 3 → XTTS v2 → S3), devuelve el `bucket` y el `key` del archivo resultante (`outputs/cancion_final.wav`).
4. El cliente descarga automáticamente el audio final desde Amazon S3 a una carpeta temporal local y notifica al usuario que la canción está lista para reproducirse.

