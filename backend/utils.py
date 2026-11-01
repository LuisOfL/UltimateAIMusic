"""
Utilidades del pipeline de generación musical con IA (SealMusic).

Contiene funciones auxiliares para:
- Extracción de texto desde archivos PDF almacenados en Amazon S3 (pdfplumber).
- Separación de pistas vocales e instrumentales con Demucs y conversión con FFmpeg.
- Transcripción de audio con marcas de tiempo mediante OpenAI Whisper.
- Generación de letras educativas con AWS Bedrock (Converse API - Gemma 3).
- Clonación de voz multilingüe (Coqui TTS XTTS v2) y mezcla de audio (pydub).
- Gestión de archivos, URLs prefirmadas y registros en el Data Lake (Amazon S3).
"""

import csv
import io
import os
import subprocess
import tempfile

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
import pdfplumber
from pydub import AudioSegment
from TTS.api import TTS
import whisper

# ── Configuración por defecto de AWS y Modelos ───────────────────────────────
DEFAULT_S3_BUCKET = os.environ.get("S3_BUCKET_NAME", "music-project-ia")
DEFAULT_S3_REGION = os.environ.get("AWS_REGION", "us-east-2")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "google.gemma-3-12b-it")
XTTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"


def extraer_nombre(path: str) -> str:
    """Extrae el nombre base de un archivo sin su extensión."""
    return os.path.splitext(os.path.basename(path))[0]


def extraer_texto_pdf_s3(bucket: str, key: str) -> str:
    """
    Descarga un archivo PDF desde Amazon S3 y extrae el texto de todas sus páginas.

    Args:
        bucket: Nombre del bucket en S3.
        key: Ruta (key) del archivo PDF dentro del bucket.

    Returns:
        Texto completo concatenado de todas las páginas del PDF.
    """
    s3 = boto3.client("s3")
    with tempfile.TemporaryDirectory() as tmpdir:
        local_pdf = os.path.join(tmpdir, "file.pdf")
        s3.download_file(bucket, key, local_pdf)

        texto = ""
        with pdfplumber.open(local_pdf) as pdf:
            for pagina in pdf.pages:
                contenido = pagina.extract_text()
                if contenido:
                    texto += contenido + "\n"
        return texto


def separar_y_subir_audio(archivo: str, bucket: str, output_prefix: str = "results") -> None:
    """
    Separa una canción en pista vocal e instrumental usando Demucs (`--two-stems=vocals`),
    convierte las salidas WAV a MP3 con FFmpeg y las sube a Amazon S3.

    Args:
        archivo: Ruta local del archivo de audio de entrada.
        bucket: Nombre del bucket de destino en S3.
        output_prefix: Prefijo de carpeta en S3 donde se alojarán las pistas separadas.
    """
    s3 = boto3.client("s3")
    try:
        nombre = extraer_nombre(archivo)
        subprocess.run(["demucs", "--two-stems=vocals", archivo], check=True)

        output_folder = os.path.join("separated", "htdemucs", nombre)

        for root, _, files in os.walk(output_folder):
            for file in files:
                if file.endswith(".wav"):
                    wav_path = os.path.join(root, file)
                    mp3_path = wav_path.replace(".wav", ".mp3")

                    subprocess.run(
                        ["ffmpeg", "-y", "-i", wav_path, "-b:a", "192k", mp3_path],
                        check=True,
                    )

                    s3_key = f"{output_prefix}/{nombre}/{file.replace('.wav', '.mp3')}"
                    s3.upload_file(mp3_path, bucket, s3_key)
    except Exception as e:
        print(f"Error en separar_y_subir_audio: {e}")
        raise


def transcribir_audio_s3(
    bucket_name: str,
    s3_key: str,
    model_name: str = "base",
    language: str = "es",
) -> dict:
    """
    Descarga una pista de audio desde S3 y la transcribe con OpenAI Whisper.

    Args:
        bucket_name: Nombre del bucket en S3.
        s3_key: Ruta del archivo de audio en S3.
        model_name: Tamaño del modelo Whisper ('tiny', 'base', 'small', 'medium', 'large').
        language: Código ISO del idioma de transcripción.

    Returns:
        Diccionario con 'texto_completo' y la lista de 'segmentos' con marcas de tiempo.
    """
    s3 = boto3.client("s3")
    obj = s3.get_object(Bucket=bucket_name, Key=s3_key)
    audio_bytes = obj["Body"].read()

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        local_file = f.name
        f.write(audio_bytes)

    try:
        model = whisper.load_model(model_name)
        result = model.transcribe(local_file, language=language)
        return {
            "texto_completo": result["text"],
            "segmentos": result["segments"],
        }
    finally:
        if os.path.exists(local_file):
            os.remove(local_file)


def llamar_qwen(texto_pdf: str, letra_original: str, num_lines: int, idioma: str) -> str:
    """
    Invoca AWS Bedrock (Converse API) para generar una letra educativa basada
    estrictamente en los conceptos del PDF y ajustada a la métrica de la canción base.

    Args:
        texto_pdf: Contenido teórico extraído del PDF.
        letra_original: Transcripción de la canción de referencia.
        num_lines: Número exacto de líneas (segmentos) a generar.
        idioma: Idioma objetivo de la letra generada.

    Returns:
        Letra educativa generada línea por línea.
    """
    client = boto3.client("bedrock-runtime", region_name=BEDROCK_REGION)

    prompt = f"""
SISTEMA: Eres un extractor de datos técnicos.
Tu objetivo es tomar la INFORMACIÓN del PDF y darle el ritmo de la ESTRUCTURA sugerida.

[DATOS TÉCNICOS DEL PDF]
{texto_pdf}

[ESTRUCTURA RÍTMICA A SEGUIR]
{letra_original}

[REGLAS CRÍTICAS]
- OBLIGATORIO: Solo usa conceptos encontrados en el 'DATOS TÉCNICOS DEL PDF'.
- Genera exactamente {num_lines} líneas.
- La letra debe estar en idioma {idioma}.
- No saludes, no expliques, solo entrega la letra educativa.

RESULTADO (CANCIÓN TÉCNICA):
"""

    messages = [{"role": "user", "content": [{"text": prompt}]}]

    try:
        response = client.converse(
            modelId=BEDROCK_MODEL_ID,
            messages=messages,
            inferenceConfig={
                "maxTokens": 1000,
                "temperature": 0.7,
                "topP": 0.9,
            },
        )
        return response["output"]["message"]["content"][0]["text"]
    except ClientError as e:
        return f"Error de cliente: {e}"
    except Exception as e:
        return f"Error inesperado: {e}"


def generar_y_mezclar_tts_s3(
    resultado: str,
    bucket: str,
    voice_key: str,
    instrumental_key: str,
    output_key: str,
    segmentos_whisper: list,
    language: str = "en",
    instrumental_gain: int = -8,
    voice_gain: int = 5,
) -> str:
    """
    Clona la voz de referencia con XTTS v2 para cada línea generada y la superpone
    sobre la pista instrumental respetando los tiempos originales de Whisper.

    Pasos:
    1. Descarga la voz de referencia y la pista instrumental desde S3.
    2. Sintetiza cada verso mediante Coqui TTS (XTTS v2).
    3. Superpone (overlay) cada segmento vocal sobre el instrumental en su timestamp.
    4. Exporta el MP3 resultante y lo sube a S3.
    """
    s3 = boto3.client("s3")
    tts = TTS(XTTS_MODEL_NAME)

    generated_lines = [x.strip() for x in resultado.split("\n") if x.strip()]

    with tempfile.TemporaryDirectory() as tmpdir:
        local_voice = os.path.join(tmpdir, "voice.mp3")
        local_instrumental = os.path.join(tmpdir, "instrumental.mp3")

        s3.download_file(bucket, voice_key, local_voice)
        s3.download_file(bucket, instrumental_key, local_instrumental)

        instrumental = AudioSegment.from_mp3(local_instrumental) + instrumental_gain
        final_audio = instrumental

        max_len = min(len(generated_lines), len(segmentos_whisper))

        for i in range(max_len):
            try:
                text = generated_lines[i]
                print(f"Generando línea {i}")

                wav_path = os.path.join(tmpdir, f"line_{i}.wav")
                tts.tts_to_file(
                    text=text,
                    speaker_wav=local_voice,
                    language=language,
                    file_path=wav_path,
                )

                voice = AudioSegment.from_wav(wav_path) + voice_gain
                start_ms = int(segmentos_whisper[i]["start"] * 1000)

                print(f"Overlay línea {i} en {start_ms} ms")
                final_audio = final_audio.overlay(voice, position=start_ms)
            except Exception as e:
                print(f"Error línea {i}: {e}")

        final_local = os.path.join(tmpdir, "final.mp3")
        final_audio.export(final_local, format="mp3")

        s3.upload_file(final_local, bucket, output_key)
        return f"s3://{bucket}/{output_key}"


def subir_archivos(path_pdf: str, path_song: str, bucket: str = DEFAULT_S3_BUCKET) -> list[str]:
    """Sube el archivo PDF y la canción de referencia a las carpetas de entrada en S3."""
    pdf_name = os.path.basename(path_pdf)
    song_name = os.path.basename(path_song)

    s3 = boto3.client("s3")
    s3_pdf_key = f"inputs/pdfs/{pdf_name}"
    s3_song_key = f"inputs/songs/{song_name}"

    s3.upload_file(path_pdf, bucket, s3_pdf_key)
    s3.upload_file(path_song, bucket, s3_song_key)

    return [s3_pdf_key, s3_song_key]


def genera_url(bucket: str, key: str, expires_in: int = 3600) -> str:
    """Genera una URL prefirmada (SigV4) de S3 para descargar o reproducir el resultado."""
    s3 = boto3.client(
        "s3",
        region_name=DEFAULT_S3_REGION,
        config=Config(signature_version="s3v4"),
    )
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )


def agregar_registro_csv_s3(bucket_name: str, csv_key: str, nuevo_registro: list) -> None:
    """
    Descarga un archivo CSV de control desde S3 (o lo inicializa si no existe),
    agrega una nueva fila de metadatos y lo vuelve a subir al bucket.
    """
    s3_client = boto3.client("s3")

    try:
        response = s3_client.get_object(Bucket=bucket_name, Key=csv_key)
        contenido_existente = response["Body"].read().decode("utf-8")
    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchKey":
            contenido_existente = "ruta_s3,ruta_letra,cognito_id\n"
        else:
            raise

    csv_buffer = io.StringIO(contenido_existente)
    csv_buffer.seek(0, io.SEEK_END)
    writer = csv.writer(csv_buffer)
    writer.writerow(nuevo_registro)

    s3_client.put_object(
        Bucket=bucket_name,
        Key=csv_key,
        Body=csv_buffer.getvalue().encode("utf-8"),
        ContentType="text/csv",
    )
