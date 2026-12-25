"""
AI educational song generation pipeline orchestrator (SealMusic).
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
    Executes the complete music creation workflow:
    1. Uploads the PDF and base song to Amazon S3.
    2. Extracts the text content from the PDF.
    3. Separates the vocal and instrumental tracks using Demucs.
    4. Transcribes the original vocals with timestamps (Whisper).
    5. Generates the new educational lyrics with AWS Bedrock and saves them to S3.
    6. Synthesizes the sung track with ACE-Step 1.5 (cover mode) following the base melody.
    7. Generates a presigned URL for the final MP3 and registers the song in the Data Lake.
    """
    # 1. Upload original files to S3
    rutas_s3 = subir_archivos(pdf_local, song_local, bucket=bucket_name)
    pdf_s3_path = rutas_s3[0]
    song_name = extraer_nombre(song_local)

    # 2. Extract text from PDF
    texto = extraer_texto_pdf_s3(bucket_name, pdf_s3_path)

    # 3. Audio separation (vocals and instrumental)
    separar_y_subir_audio(song_local, bucket_name)

    # 4. Transcription with timestamps
    datos_transcripcion = transcribir_audio_s3(
        bucket_name,
        f"results/{song_name}/vocals.mp3",
    )

    # 5. Generate educational lyrics with AI (AWS Bedrock)
    resultado = llamar_qwen(
        texto_pdf=texto,
        letra_original=datos_transcripcion["texto_completo"],
        num_lines=len(datos_transcripcion["segmentos"]),
        idioma=idioma,
    )

    # Save lyrics (.txt) directly to S3 from memory
    s3_client = boto3.client("s3")
    letra_txt_key = f"letras/{song_name}_letra.txt"
    s3_client.put_object(
        Bucket=bucket_name,
        Key=letra_txt_key,
        Body=resultado.encode("utf-8"),
        ContentType="text/plain; charset=utf-8",
    )

    # 6. Synthesize sung track with ACE-Step 1.5 (.mp3)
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

    # 7. Generate presigned URL for the result
    url = genera_url(bucket_name, output_key_final)

    # 8. Register metadata in the Data Lake CSV catalog on S3
    registro_a_subir = [output_key_final, letra_txt_key, cognito_id]
    agregar_registro_csv_s3(bucket_name, CSV_CONTROL_S3_KEY, registro_a_subir)

    return url
