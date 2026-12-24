"""
Orquestador del pipeline de generación de canciones educativas con IA (SealMusic).
"""

import boto3
from utils import (
    agregar_registro_csv_s3,
    extraer_nombre,
    extraer_texto_pdf_s3,
    genera_url,
    generar_y_mezclar_tts_s3,
    llamar_qwen,
    separar_y_subir_audio,
    subir_archivos,
    transcribir_audio_s3,
)

CSV_CONTROL_S3_KEY = "DataLakeCanciones/option_one.csv"


def pipeline(
    bucket_name: str,
    idioma: str,
    pdf_local: str,
    song_local: str,
    cognito_id: str,
) -> str:
    """
    Ejecuta el flujo completo de creación musical:
    1. Sube el PDF y la canción base a Amazon S3.
    2. Extrae el contenido textual del PDF.
    3. Separa la pista vocal e instrumental con Demucs.
    4. Transcribe la voz original con marcas de tiempo (Whisper).
    5. Genera la nueva letra educativa con AWS Bedrock y la guarda en S3.
    6. Sintetiza la canción cantada con ACE-Step 1.5 (modo cover) siguiendo la melodía base.
    7. Genera una URL prefirmada del MP3 final y registra la canción en el Data Lake.
    """
    # 1. Subir archivos originales a S3
    rutas_s3 = subir_archivos(pdf_local, song_local, bucket=bucket_name)
    pdf_s3_path = rutas_s3[0]
    song_name = extraer_nombre(song_local)

    # 2. Extraer texto del PDF
    texto = extraer_texto_pdf_s3(bucket_name, pdf_s3_path)

    # 3. Separación de audio (voz e instrumental)
    separar_y_subir_audio(song_local, bucket_name)

    # 4. Transcripción con marcas de tiempo
    datos_transcripcion = transcribir_audio_s3(
        bucket_name,
        f"results/{song_name}/vocals.mp3",
    )

    # 5. Generar letra educativa con IA (AWS Bedrock)
    resultado = llamar_qwen(
        texto_pdf=texto,
        letra_original=datos_transcripcion["texto_completo"],
        num_lines=len(datos_transcripcion["segmentos"]),
        idioma=idioma,
    )

    # Guardar letra (.txt) directamente en S3 desde memoria
    s3_client = boto3.client("s3")
    letra_txt_key = f"letras/{song_name}_letra.txt"
    s3_client.put_object(
        Bucket=bucket_name,
        Key=letra_txt_key,
        Body=resultado.encode("utf-8"),
        ContentType="text/plain; charset=utf-8",
    )

    # 6. Sintetizar canción cantada con ACE-Step 1.5 (.mp3)
    output_key_final = f"outputs/{song_name}.mp3"
    generar_y_mezclar_tts_s3(
        resultado=resultado,
        bucket=bucket_name,
        voice_key=f"results/{song_name}/vocals.mp3",
        instrumental_key=f"results/{song_name}/no_vocals.mp3",
        output_key=output_key_final,
        segmentos_whisper=datos_transcripcion["segmentos"],
        language=idioma,
        src_audio_key=rutas_s3[1],
    )

    # 7. Generar URL prefirmada del resultado
    url = genera_url(bucket_name, output_key_final)

    # 8. Registrar metadatos en el catálogo CSV del Data Lake en S3
    registro_a_subir = [output_key_final, letra_txt_key, cognito_id]
    agregar_registro_csv_s3(bucket_name, CSV_CONTROL_S3_KEY, registro_a_subir)

    return url
