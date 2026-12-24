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
import re
import subprocess
import tempfile

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
import numpy as np
import pdfplumber
from pydub import AudioSegment, effects
import torch
from TTS.api import TTS
import whisper

# ── Configuración por defecto de AWS y Modelos ───────────────────────────────
DEFAULT_S3_BUCKET = os.environ.get("S3_BUCKET_NAME", "music-project-ia")
DEFAULT_S3_REGION = os.environ.get("AWS_REGION", "us-east-2")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "google.gemma-3-12b-it")
XTTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"

# Caché en memoria de modelos para no recargarlos en cada petición
_WHISPER_MODELS: dict[str, object] = {}
_TTS_MODEL: TTS | None = None
_THREADS_CONFIGURED = False


def _configure_cpu_threads() -> None:
    """Configura los hilos de PyTorch para aprovechar múltiples núcleos en CPU."""
    global _THREADS_CONFIGURED
    if not _THREADS_CONFIGURED and not torch.cuda.is_available():
        torch.set_num_threads(min(8, os.cpu_count() or 4))
        _THREADS_CONFIGURED = True


def _get_whisper_model(model_name: str):
    """Retorna el modelo Whisper cacheado en memoria."""
    _configure_cpu_threads()
    if model_name not in _WHISPER_MODELS:
        _WHISPER_MODELS[model_name] = whisper.load_model(model_name)
    return _WHISPER_MODELS[model_name]


def _get_tts_model() -> TTS:
    """Retorna el modelo XTTS v2 cacheado en memoria."""
    global _TTS_MODEL
    _configure_cpu_threads()
    if _TTS_MODEL is None:
        _TTS_MODEL = TTS(XTTS_MODEL_NAME)
    return _TTS_MODEL


def extraer_nombre(path: str) -> str:
    """Extrae el nombre base de un archivo sin su extensión ni el prefijo temporal UUID."""
    base = os.path.splitext(os.path.basename(path))[0]
    return re.sub(
        r"^temp_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_",
        "",
        base,
        flags=re.IGNORECASE,
    )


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


def _s3_key_exists(s3_client, bucket: str, key: str) -> bool:
    """Verifica si un objeto ya existe en S3 para evitar reprocesamiento."""
    try:
        s3_client.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError:
        return False


def separar_y_subir_audio(archivo: str, bucket: str, output_prefix: str = "results") -> None:
    """
    Separa una canción en pista vocal e instrumental usando Demucs (`--two-stems=vocals`),
    convierte las salidas WAV a MP3 con FFmpeg y las sube a Amazon S3.
    Si ambas pistas ya existen en S3, omite la separación para ahorrar tiempo.
    """
    s3 = boto3.client("s3")
    try:
        nombre = extraer_nombre(archivo)
        vocals_key = f"{output_prefix}/{nombre}/vocals.mp3"
        no_vocals_key = f"{output_prefix}/{nombre}/no_vocals.mp3"
        if _s3_key_exists(s3, bucket, vocals_key) and _s3_key_exists(s3, bucket, no_vocals_key):
            print(f"[Cache S3] Pistas separadas ya existen para '{nombre}', omitiendo Demucs.")
            return

        raw_name = os.path.splitext(os.path.basename(archivo))[0]
        jobs = str(min(4, os.cpu_count() or 2))
        subprocess.run(["demucs", "--two-stems=vocals", "-j", jobs, archivo], check=True)

        output_folder = os.path.join("separated", "htdemucs", raw_name)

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


def _agrupar_segmentos(
    segmentos: list,
    max_gap_s: float = 1.2,
    max_dur_s: float = 12.0,
) -> list:
    """Agrupa segmentos cortos consecutivos de Whisper para reducir llamadas a XTTS."""
    if not segmentos:
        return []
    agrupados = [dict(segmentos[0])]
    for seg in segmentos[1:]:
        prev = agrupados[-1]
        gap = seg["start"] - prev["end"]
        nueva_dur = seg["end"] - prev["start"]
        if gap <= max_gap_s and nueva_dur <= max_dur_s:
            prev["end"] = seg["end"]
            prev["text"] = f"{prev.get('text', '').strip()} {seg.get('text', '').strip()}".strip()
        else:
            agrupados.append(dict(seg))
    return agrupados


def transcribir_audio_s3(
    bucket_name: str,
    s3_key: str,
    model_name: str = "tiny",
    language: str | None = None,
) -> dict:
    """
    Descarga una pista de audio desde S3 y la transcribe con OpenAI Whisper.

    Args:
        bucket_name: Nombre del bucket en S3.
        s3_key: Ruta del archivo de audio en S3.
        model_name: Tamaño del modelo Whisper ('tiny', 'base', 'small', 'medium', 'large').
        language: Código ISO del idioma de transcripción (None para autodetección).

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
        model = _get_whisper_model(model_name)
        transcribe_kwargs = {
            "fp16": torch.cuda.is_available(),
            "condition_on_previous_text": False,
        }
        if language:
            transcribe_kwargs["language"] = language
        result = model.transcribe(local_file, **transcribe_kwargs)
        segmentos = _agrupar_segmentos(result["segments"])
        return {
            "texto_completo": result["text"],
            "segmentos": segmentos,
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
- Genera exactamente {num_lines} líneas de letra cantable (una por línea, sin líneas vacías).
- PROHIBIDO incluir encabezados o etiquetas como "(Verso 1)", "[Coro]", "Estrofa 1:", numeraciones ni títulos.
- Cada línea debe tener entre 12 y 18 palabras para cubrir bien el tiempo musical sin dejar silencios largos.
- La letra debe estar en idioma {idioma}.
- No saludes, no expliques, solo entrega las {num_lines} líneas de letra educativa.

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


def _limpiar_lineas_letra(resultado: str) -> list[str]:
    """Filtra encabezados de sección como (Verso 1) o [Coro] y numeraciones."""
    patron_encabezado = re.compile(
        r"^\s*[\(\[\*#]*\s*(verso|coro|estrofa|puente|intro|outro|pre-?coro|chorus|verse|bridge|refr[aá]n)\b[^a-zA-Z0-9]*\d*[\)\]\*#:]*\s*$",
        flags=re.IGNORECASE,
    )
    lineas = []
    for raw in resultado.split("\n"):
        linea = raw.strip()
        if not linea or patron_encabezado.match(linea):
            continue
        linea = re.sub(r"^\s*(?:\d+[\.\)\-]\s*|[-•*]\s*)", "", linea).strip()
        if linea:
            lineas.append(linea)
    return lineas


def _preparar_referencia_vocal(
    local_voice: str,
    segmentos_whisper: list,
    tmpdir: str,
) -> str:
    """Extrae la ventana de 6 s con mayor energía vocal limpia (RMS) en WAV mono 24 kHz."""
    audio_voz = AudioSegment.from_mp3(local_voice)
    ref_path = os.path.join(tmpdir, "speaker_ref.wav")

    dur_total = len(audio_voz)
    win_ms = 6000
    if dur_total <= win_ms:
        mejor_clip = audio_voz
    else:
        inicio_busqueda = 10000 if dur_total > 30000 else 0
        mejor_clip = audio_voz[inicio_busqueda : inicio_busqueda + win_ms]
        mejor_rms = mejor_clip.rms
        for pos in range(inicio_busqueda, dur_total - win_ms + 1, 2000):
            candidato = audio_voz[pos : pos + win_ms]
            if candidato.rms > mejor_rms:
                mejor_rms = candidato.rms
                mejor_clip = candidato

    mejor_clip = effects.normalize(mejor_clip.set_channels(1).set_frame_rate(24000), headroom=2.0)
    mejor_clip.export(ref_path, format="wav")
    return ref_path


def _ajustar_duracion_voz(
    wav_path: str,
    max_duration_ms: int,
    tmpdir: str,
    idx: int,
) -> AudioSegment:
    """Ajusta el tempo de la voz sintetizada para que quepa en su ventana sin solaparse."""
    voice = AudioSegment.from_wav(wav_path)
    if max_duration_ms <= 0 or len(voice) <= max_duration_ms:
        return voice

    ratio = min(1.45, len(voice) / max_duration_ms)
    if ratio > 1.05:
        stretched_path = os.path.join(tmpdir, f"line_{idx}_fit.wav")
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", wav_path,
                    "-filter:a", f"atempo={ratio:.3f}",
                    stretched_path,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            voice = AudioSegment.from_wav(stretched_path)
        except Exception:
            pass

    if len(voice) > max_duration_ms:
        voice = voice[:max_duration_ms].fade_out(min(120, max_duration_ms // 4))
    return voice


def generar_y_mezclar_tts_s3(
    resultado: str,
    bucket: str,
    voice_key: str,
    instrumental_key: str,
    output_key: str,
    segmentos_whisper: list,
    language: str = "en",
    instrumental_gain: int = -4,
    voice_gain: int = 1,
) -> str:
    """
    Clona la voz de referencia con XTTS v2 para cada línea generada y la superpone
    sobre la pista instrumental respetando los tiempos originales de Whisper.

    Pasos:
    1. Descarga la voz de referencia y la pista instrumental desde S3.
    2. Extrae un clip limpio de referencia vocal (WAV mono 24 kHz).
    3. Sintetiza cada verso mediante Coqui TTS (XTTS v2) y ajusta su duración.
    4. Normaliza, unifica a 44.1 kHz estéreo y superpone cada segmento sin solapes.
    5. Normaliza la mezcla final, exporta a MP3 192k y la sube a S3.
    """
    s3 = boto3.client("s3")
    tts = _get_tts_model()

    generated_lines = _limpiar_lineas_letra(resultado)

    with tempfile.TemporaryDirectory() as tmpdir:
        local_voice = os.path.join(tmpdir, "voice.mp3")
        local_instrumental = os.path.join(tmpdir, "instrumental.mp3")

        s3.download_file(bucket, voice_key, local_voice)
        s3.download_file(bucket, instrumental_key, local_instrumental)

        speaker_ref = _preparar_referencia_vocal(local_voice, segmentos_whisper, tmpdir)

        instrumental = AudioSegment.from_mp3(local_instrumental).set_frame_rate(44100).set_channels(2)
        instrumental = effects.normalize(instrumental, headroom=2.0) + instrumental_gain
        final_audio = instrumental

        xtts_model = getattr(getattr(tts, "synthesizer", None), "tts_model", None)
        gpt_cond_latent = None
        speaker_embedding = None
        if xtts_model is not None and hasattr(xtts_model, "get_conditioning_latents"):
            gpt_cond_latent, speaker_embedding = xtts_model.get_conditioning_latents(
                audio_path=[speaker_ref]
            )

        max_len = min(len(generated_lines), len(segmentos_whisper))

        for i in range(max_len):
            try:
                text = generated_lines[i]
                print(f"Generando línea {i + 1}/{max_len}", flush=True)

                start_ms = int(segmentos_whisper[i]["start"] * 1000)
                if i + 1 < max_len:
                    next_start_ms = int(segmentos_whisper[i + 1]["start"] * 1000)
                    max_dur_ms = max(400, next_start_ms - start_ms - 80)
                else:
                    max_dur_ms = max(400, len(final_audio) - start_ms)

                if gpt_cond_latent is not None and speaker_embedding is not None:
                    out = xtts_model.inference(
                        text=text,
                        language=language,
                        gpt_cond_latent=gpt_cond_latent,
                        speaker_embedding=speaker_embedding,
                        enable_text_splitting=False,
                    )
                    wav_np = np.clip(np.asarray(out["wav"], dtype=np.float32), -1.0, 1.0)
                    pcm16 = (wav_np * 32767.0).astype(np.int16)
                    voice = AudioSegment(pcm16.tobytes(), frame_rate=24000, sample_width=2, channels=1)
                    if len(voice) > max_dur_ms:
                        wav_path = os.path.join(tmpdir, f"line_{i}.wav")
                        voice.export(wav_path, format="wav")
                        voice = _ajustar_duracion_voz(wav_path, max_dur_ms, tmpdir, i)
                else:
                    wav_path = os.path.join(tmpdir, f"line_{i}.wav")
                    tts.tts_to_file(
                        text=text,
                        speaker_wav=speaker_ref,
                        language=language,
                        file_path=wav_path,
                        split_sentences=False,
                    )
                    voice = _ajustar_duracion_voz(wav_path, max_dur_ms, tmpdir, i)

                voice = voice.set_frame_rate(44100).set_channels(2)
                voice = effects.normalize(voice, headroom=3.0) + voice_gain

                print(f"Overlay línea {i + 1}/{max_len} en {start_ms} ms", flush=True)
                final_audio = final_audio.overlay(voice, position=start_ms, gain_during_overlay=-5)
            except Exception as e:
                print(f"Error línea {i}: {e}", flush=True)

        final_audio = effects.normalize(final_audio, headroom=1.0)
        final_local = os.path.join(tmpdir, "final.mp3")
        final_audio.export(final_local, format="mp3", bitrate="192k")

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
