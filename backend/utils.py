"""
Utilidades del pipeline de generación musical con IA (SealMusic).

Contiene funciones auxiliares para:
- Extracción de texto desde archivos PDF almacenados en Amazon S3 (pdfplumber).
- Separación de pistas vocales e instrumentales con Demucs y conversión con FFmpeg.
- Transcripción de audio con marcas de tiempo mediante OpenAI Whisper.
- Generación de letras educativas con AWS Bedrock (Converse API - Gemma 3).
- Clonación de voz multilingüe (Coqui TTS XTTS v2) y mezcla de audio (pydub).
+ Síntesis de canto musical con IA (ACE-Step 1.5) en modo cover/remix (API local o in-process).
- Gestión de archivos, URLs prefirmadas y registros en el Data Lake (Amazon S3).
"""

import csv
import io
import json
import os
import re
import subprocess
import tempfile
import time

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
import numpy as np
import pdfplumber
from pydub import AudioSegment, effects
import requests
import soundfile as sf
import torch
import torchaudio
import whisper

from config import require_env

# ── Configuración de AWS y Modelos (desde .env / AWS Secrets Manager) ────────
DEFAULT_S3_BUCKET = require_env("S3_BUCKET_NAME")
DEFAULT_S3_REGION = require_env("AWS_REGION")
BEDROCK_REGION = require_env("BEDROCK_REGION")
BEDROCK_MODEL_ID = require_env("BEDROCK_MODEL_ID")

# Configuración de ACE-Step 1.5 (optimizado para RTX 4050 6 GB VRAM)
ACESTEP_API_URL = os.environ.get("ACESTEP_API_URL", "http://127.0.0.1:8001").rstrip("/")
ACESTEP_PROJECT_ROOT = os.environ.get("ACESTEP_PROJECT_ROOT", "")
ACESTEP_MODEL_CONFIG = os.environ.get("ACESTEP_MODEL_CONFIG", "acestep-v15-turbo")
ACESTEP_COVER_STRENGTH = float(os.environ.get("ACESTEP_COVER_STRENGTH", "0.75"))
ACESTEP_INFER_STEPS = int(os.environ.get("ACESTEP_INFER_STEPS", "8"))
ACESTEP_DEFAULT_CAPTION = os.environ.get(
    "ACESTEP_DEFAULT_CAPTION",
    "catchy melodic pop song, clear expressive singing vocals, studio production",
)

# Caché en memoria de modelos para no recargarlos en cada petición
_WHISPER_MODELS: dict[str, object] = {}
_ACESTEP_HANDLER = None
_ACESTEP_PROCESS: subprocess.Popen | None = None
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


def _get_acestep_handler():
    """Inicializa y cachea AceStepHandler in-process si el paquete `acestep` está instalado."""
    global _ACESTEP_HANDLER
    if _ACESTEP_HANDLER is None:
        from acestep.handler import AceStepHandler

        handler = AceStepHandler()
        device = "cuda" if torch.cuda.is_available() else "cpu"
        project_root = ACESTEP_PROJECT_ROOT or os.getcwd()
        handler.initialize_service(
            project_root=project_root,
            config_path=ACESTEP_MODEL_CONFIG,
            device=device,
            offload_to_cpu=True,
        )
        _ACESTEP_HANDLER = handler
    return _ACESTEP_HANDLER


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


def _formatear_letra_acestep(resultado: str, perfil_vocal: str = "male") -> str:
    """Limpia la letra y la estructura en bloques [Verse]/[Chorus] para ACE-Step 1.5."""
    lineas = _limpiar_lineas_letra(resultado)
    if not lineas:
        return resultado.strip()

    bloques = []
    tam_bloque = 4
    for idx in range(0, len(lineas), tam_bloque):
        bloque_idx = idx // tam_bloque
        etiqueta = "[Chorus]" if bloque_idx % 3 == 1 else "[Verse]"
        if perfil_vocal == "duet":
            voz_tag = "(Male Vocal)" if bloque_idx % 2 == 0 else "(Female Vocal)"
        elif perfil_vocal == "female":
            voz_tag = "(Female Vocal)"
        else:
            voz_tag = "(Male Vocal)"
        bloques.append(f"{etiqueta}\n{voz_tag}\n" + "\n".join(lineas[idx : idx + tam_bloque]))
    return "\n\n".join(bloques)


def _detectar_perfil_vocal(voice_path: str, tmpdir: str) -> tuple[str, str]:
    """
    Analiza el pitch (F0) con corrección de octava de la pista vocal original (`vocals.mp3`)
    para determinar si canta un hombre, una mujer o ambos (dúo intercalado).

    Returns:
        Tupla (perfil, descripcion_caption) donde perfil es 'male', 'female' o 'duet'.
    """
    male_desc = "male lead vocals, male singer, masculine voice, no female vocals"
    female_desc = "female lead vocals, female singer, feminine voice, no male vocals"
    duet_desc = "male and female duet, alternating male and female lead vocals"

    try:
        wav_16k = os.path.join(tmpdir, "vocals_pitch_16k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", voice_path, "-ar", "16000", "-ac", "1", wav_16k],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        audio_np, sr = sf.read(wav_16k, dtype="float32")
        if audio_np.ndim > 1:
            audio_np = audio_np.mean(axis=1)

        hop = int(sr * 0.01)
        win = int(sr * 0.04)
        wav_t = torch.from_numpy(audio_np).unsqueeze(0)
        pitch = torchaudio.functional.detect_pitch_frequency(
            wav_t,
            sample_rate=sr,
            frame_time=0.01,
            freq_low=65,
            freq_high=360,
        ).squeeze(0)

        rms_frames = [
            float((audio_np[i * hop : (i + 1) * hop] ** 2).mean() ** 0.5)
            if len(audio_np[i * hop : (i + 1) * hop])
            else 0.0
            for i in range(pitch.shape[0])
        ]
        rms_t = torch.tensor(rms_frames)
        thr = max(0.015, float(rms_t.quantile(0.60)) * 0.35)

        valid_idx = ((rms_t >= thr) & (pitch >= 65.0) & (pitch <= 360.0)).nonzero(as_tuple=True)[0]
        if len(valid_idx) < 20:
            return "male", male_desc

        # Corrección de octava para evitar que un tenor masculino se detecte al doble (ej. 200Hz en vez de 100Hz)
        step = max(1, len(valid_idx) // 1500)
        hann = np.hanning(win)
        f0_corr = []
        for idx in valid_idx[::step]:
            s = int(idx) * hop
            seg = audio_np[s : s + win]
            if len(seg) < win:
                continue
            f = float(pitch[idx])
            if f > 170.0:
                spec = np.abs(np.fft.rfft(seg * hann))
                half_bin = int(round((f / 2.0) * win / sr))
                full_bin = int(round(f * win / sr))
                if 0 < half_bin < len(spec) and full_bin < len(spec):
                    if spec[half_bin] > 0.30 * spec[full_bin]:
                        f = f / 2.0
            f0_corr.append(f)

        if len(f0_corr) < 20:
            return "male", male_desc

        arr = np.asarray(f0_corr, dtype=np.float32)
        p25, median_f0, p75 = np.percentile(arr, [25, 50, 75])
        male_share = float((arr <= 165.0).mean())
        female_share = float((arr >= 210.0).mean())

        print(
            f"[Voz] F0 p25={p25:.1f} med={median_f0:.1f} p75={p75:.1f} Hz | "
            f"male={male_share:.2f} female={female_share:.2f}",
            flush=True,
        )

        if male_share >= 0.30 and female_share >= 0.42 and p25 <= 150.0 and (p75 - p25) >= 75.0:
            return "duet", duet_desc
        if median_f0 >= 205.0 and male_share < 0.18 and p25 >= 175.0:
            return "female", female_desc
        return "male", male_desc
    except Exception as exc:
        print(f"[Voz] Advertencia detectando perfil vocal ({exc}), usando perfil por defecto.", flush=True)
        return "male", male_desc


def _normalizar_idioma_acestep(language: str) -> str:
    """Normaliza códigos de idioma (ej. 'es-MX' -> 'es') para ACE-Step 1.5."""
    if not language:
        return "es"
    code = language.strip().lower().split("-")[0].split("_")[0]
    mapa = {"spanish": "es", "español": "es", "english": "en", "inglés": "en"}
    return mapa.get(code, code[:2] if len(code) >= 2 else "es")


def _extraer_ruta_o_url_audio(task_info: dict) -> str | None:
    """Extrae la ruta/URL del primer audio generado en /query_result de ACE-Step 1.5."""
    result = task_info.get("result")
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except Exception:
            return result if result else None

    if isinstance(result, list) and result:
        first = result[0]
        if isinstance(first, dict):
            return first.get("file") or first.get("url") or first.get("path")
        if isinstance(first, str):
            return first
    elif isinstance(result, dict):
        audios = result.get("audios") or result.get("files") or []
        if audios and isinstance(audios, list):
            first = audios[0]
            if isinstance(first, dict):
                return first.get("file") or first.get("url") or first.get("path")
            if isinstance(first, str):
                return first
        return result.get("file") or result.get("url") or result.get("path")
    return None


def _generar_canto_acestep_api(
    src_audio_path: str,
    lyrics: str,
    language: str,
    duration_s: float,
    caption: str,
    output_path: str,
    ref_audio_path: str | None = None,
    timeout_s: int = 1200,
) -> str:
    """Envía un trabajo 'cover' al servidor REST de ACE-Step 1.5 y descarga el MP3 cantado."""
    release_url = f"{ACESTEP_API_URL}/release_task"
    data = {
        "task_type": "cover",
        "caption": caption,
        "lyrics": lyrics,
        "vocal_language": language,
        "audio_cover_strength": str(ACESTEP_COVER_STRENGTH),
        "audio_duration": str(round(max(15.0, min(duration_s, 300.0)), 2)),
        "inference_steps": str(ACESTEP_INFER_STEPS),
        "audio_format": "mp3",
    }

    files = {"src_audio": (os.path.basename(src_audio_path), open(src_audio_path, "rb"), "audio/mpeg")}
    if ref_audio_path and os.path.exists(ref_audio_path):
        files["ref_audio"] = (os.path.basename(ref_audio_path), open(ref_audio_path, "rb"), "audio/mpeg")
    try:
        resp = requests.post(
            release_url,
            data=data,
            files=files,
            timeout=60,
        )
    finally:
        for _, fobj, _ in files.values():
            fobj.close()
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") not in (None, 200):
        raise RuntimeError(f"ACE-Step API error al enviar tarea: {payload}")

    task_id = (payload.get("data") or {}).get("task_id") or payload.get("task_id")
    if not task_id:
        raise RuntimeError(f"ACE-Step API no devolvió task_id: {payload}")

    query_url = f"{ACESTEP_API_URL}/query_result"
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        q_resp = requests.post(query_url, json={"task_id_list": [task_id]}, timeout=30)
        q_resp.raise_for_status()
        q_json = q_resp.json()

        raw_data = q_json.get("data")
        if isinstance(raw_data, list):
            tasks = raw_data
        elif isinstance(raw_data, dict):
            tasks = raw_data.get("tasks") or [raw_data]
        else:
            tasks = []

        task_info = next((t for t in tasks if isinstance(t, dict) and t.get("task_id") == task_id), None)
        if task_info is None and tasks:
            task_info = tasks[0]

        if task_info:
            status = task_info.get("status")
            if status == 1:
                audio_ref = _extraer_ruta_o_url_audio(task_info)
                if not audio_ref:
                    raise RuntimeError(f"ACE-Step completó la tarea sin ruta de audio: {task_info}")

                if audio_ref.startswith("http://") or audio_ref.startswith("https://"):
                    dl = requests.get(audio_ref, timeout=120)
                elif audio_ref.startswith("/v1/audio"):
                    dl = requests.get(f"{ACESTEP_API_URL}{audio_ref}", timeout=120)
                elif os.path.exists(audio_ref):
                    with open(audio_ref, "rb") as src, open(output_path, "wb") as dst:
                        dst.write(src.read())
                    return output_path
                else:
                    dl = requests.get(
                        f"{ACESTEP_API_URL}/v1/audio",
                        params={"path": audio_ref},
                        timeout=120,
                    )

                dl.raise_for_status()
                with open(output_path, "wb") as dst:
                    dst.write(dl.content)
                return output_path

            if status == 2:
                raise RuntimeError(f"ACE-Step falló la generación: {task_info.get('error') or task_info}")

        time.sleep(2.5)

    raise TimeoutError(f"ACE-Step API superó el tiempo límite ({timeout_s}s) para task_id={task_id}")


def _acestep_api_disponible() -> bool:
    """Comprueba si el worker interno de ACE-Step 1.5 ya está escuchando."""
    try:
        resp = requests.get(f"{ACESTEP_API_URL}/docs", timeout=2)
        return resp.status_code < 500
    except Exception:
        return False


def _asegurar_acestep_worker() -> None:
    """Arranca automáticamente el worker de ACE-Step 1.5 si no está activo."""
    global _ACESTEP_PROCESS
    if _acestep_api_disponible():
        return

    script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_acestep_4050.ps1")
    if not os.path.exists(script_path):
        return

    if _ACESTEP_PROCESS is None or _ACESTEP_PROCESS.poll() is not None:
        print("[ACE-Step 1.5] Iniciando worker de canto automáticamente para RTX 4050...", flush=True)
        _ACESTEP_PROCESS = subprocess.Popen(
            ["powershell", "-ExecutionPolicy", "Bypass", "-File", script_path],
            cwd=os.path.dirname(script_path),
        )

    deadline = time.time() + 600
    while time.time() < deadline:
        if _acestep_api_disponible():
            print("[ACE-Step 1.5] Worker de canto listo.", flush=True)
            return
        if _ACESTEP_PROCESS.poll() is not None:
            break
        time.sleep(3)


def _cargar_audio(path: str, tmpdir: str, tag: str) -> AudioSegment:
    """Carga cualquier audio usando ffmpeg -> WAV para no depender de ffprobe en Windows."""
    if path.lower().endswith(".wav"):
        return AudioSegment.from_wav(path)
    wav_path = os.path.join(tmpdir, f"{tag}.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", path, wav_path],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return AudioSegment.from_wav(wav_path)


def _generar_canto_acestep_local(
    src_audio_path: str,
    lyrics: str,
    language: str,
    duration_s: float,
    caption: str,
    tmpdir: str,
    ref_audio_path: str | None = None,
) -> str:
    """Ejecuta ACE-Step 1.5 in-process si `acestep` está instalado en el mismo entorno Python."""
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    handler = _get_acestep_handler()
    params = GenerationParams(
        task_type="cover",
        src_audio=src_audio_path,
        reference_audio=ref_audio_path,
        caption=caption,
        lyrics=lyrics,
        vocal_language=language,
        audio_cover_strength=ACESTEP_COVER_STRENGTH,
        duration=round(max(15.0, min(duration_s, 300.0)), 2),
        inference_steps=ACESTEP_INFER_STEPS,
    )
    config = GenerationConfig(batch_size=1, audio_format="mp3")
    result = generate_music(handler, None, params, config, save_dir=tmpdir)
    if not getattr(result, "success", False) or not getattr(result, "audios", None):
        raise RuntimeError(f"Error en ACE-Step local: {getattr(result, 'error', 'desconocido')}")
    return result.audios[0]["path"]


def _extraer_solo_voz_acestep(sung_path: str, tmpdir: str) -> str | None:
    """Usa Demucs para aislar únicamente la voz cantada generada por ACE-Step 1.5."""
    demucs_out = os.path.join(tmpdir, "demucs_sung")
    jobs = str(min(4, os.cpu_count() or 2))
    try:
        subprocess.run(
            ["demucs", "--two-stems=vocals", "-j", jobs, "-o", demucs_out, sung_path],
            check=True,
        )
        base_name = os.path.splitext(os.path.basename(sung_path))[0]
        vocals_wav = os.path.join(demucs_out, "htdemucs", base_name, "vocals.wav")
        if os.path.exists(vocals_wav):
            return vocals_wav
    except Exception as exc:
        print(f"[ACE-Step 1.5] Advertencia: no se pudo aislar voz con Demucs ({exc}), usando mezcla completa.", flush=True)
    return None


def generar_y_mezclar_tts_s3(
    resultado: str,
    bucket: str,
    voice_key: str,
    instrumental_key: str,
    output_key: str,
    segmentos_whisper: list,
    language: str = "es",
    instrumental_gain: int = -3,
    voice_gain: int = 2,
    src_audio_key: str | None = None,
) -> str:
    """
    Genera la voz cantada con ACE-Step 1.5 en modo 'cover' siguiendo la canción base,
    extrae únicamente esa voz cantada con Demucs y la mezcla sobre la pista
    instrumental original (`no_vocals.mp3`) para conservar el fondo exacto.
    """
    s3 = boto3.client("s3")
    vocal_lang = _normalizar_idioma_acestep(language)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        local_voice = os.path.join(tmpdir, "orig_vocals.mp3")
        ref_voice_arg: str | None = None
        perfil_vocal = "male"
        desc_vocal = "male lead vocals, male singer, masculine voice, no female vocals"
        try:
            s3.download_file(bucket, voice_key, local_voice)
            ref_voice_arg = local_voice
            perfil_vocal, desc_vocal = _detectar_perfil_vocal(local_voice, tmpdir)
        except Exception as exc:
            print(f"[Voz] No se pudo descargar {voice_key} para análisis ({exc}).", flush=True)

        lyrics = _formatear_letra_acestep(resultado, perfil_vocal=perfil_vocal)
        caption = (
            f"catchy melodic pop song, {desc_vocal}, studio production, singing in {vocal_lang}"
            if vocal_lang
            else f"catchy melodic pop song, {desc_vocal}, studio production"
        )
        print(f"[ACE-Step 1.5] Perfil vocal detectado: {perfil_vocal}", flush=True)

        local_instrumental = os.path.join(tmpdir, "instrumental.mp3")
        s3.download_file(bucket, instrumental_key, local_instrumental)

        if src_audio_key and src_audio_key != instrumental_key:
            local_src = os.path.join(tmpdir, "src_audio.mp3")
            s3.download_file(bucket, src_audio_key, local_src)
        else:
            local_src = local_instrumental

        audio_ref = _cargar_audio(local_src, tmpdir, "src_ref")
        dur_audio_s = len(audio_ref) / 1000.0
        if segmentos_whisper:
            dur_seg_s = float(segmentos_whisper[-1].get("end", dur_audio_s)) + 2.0
            duration_s = min(dur_audio_s, max(dur_seg_s, 20.0))
        else:
            duration_s = dur_audio_s

        raw_sung_path = os.path.join(tmpdir, "acestep_sung.mp3")

        try:
            _asegurar_acestep_worker()
            print(f"[ACE-Step 1.5] Generando canción cantada ({ACESTEP_API_URL})...", flush=True)
            sung_path = _generar_canto_acestep_api(
                src_audio_path=local_src,
                lyrics=lyrics,
                language=vocal_lang,
                duration_s=duration_s,
                caption=caption,
                output_path=raw_sung_path,
                ref_audio_path=ref_voice_arg,
            )
        except requests.exceptions.ConnectionError as api_err:
            print(
                f"[ACE-Step 1.5] API en {ACESTEP_API_URL} no disponible ({api_err}). "
                "Intentando ejecución local in-process...",
                flush=True,
            )
            try:
                sung_path = _generar_canto_acestep_local(
                    src_audio_path=local_src,
                    lyrics=lyrics,
                    language=vocal_lang,
                    duration_s=duration_s,
                    caption=caption,
                    tmpdir=tmpdir,
                    ref_audio_path=ref_voice_arg,
                )
            except ImportError as imp_err:
                raise RuntimeError(
                    "No se pudo conectar con ACE-Step 1.5 API ni importar `acestep` localmente. "
                    "Inicia el servidor ACE-Step 1.5 para RTX 4050 con `backend/start_acestep_4050.ps1` "
                    f"o configura ACESTEP_API_URL (actual: {ACESTEP_API_URL})."
                ) from imp_err

        sung_vocals_path = _extraer_solo_voz_acestep(sung_path, tmpdir)
        if sung_vocals_path:
            print("[Mezcla] Combinando voz cantada de ACE-Step 1.5 con pista instrumental original...", flush=True)
            orig_inst = _cargar_audio(local_instrumental, tmpdir, "orig_inst").set_frame_rate(44100).set_channels(2)
            orig_inst = effects.normalize(orig_inst, headroom=2.0) + instrumental_gain

            sung_vocals = _cargar_audio(sung_vocals_path, tmpdir, "sung_vocals").set_frame_rate(44100).set_channels(2)
            sung_vocals = effects.normalize(sung_vocals, headroom=2.0) + voice_gain

            final_audio = orig_inst.overlay(sung_vocals, position=0, gain_during_overlay=-3)
        else:
            final_audio = _cargar_audio(sung_path, tmpdir, "sung_final").set_frame_rate(44100).set_channels(2)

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
