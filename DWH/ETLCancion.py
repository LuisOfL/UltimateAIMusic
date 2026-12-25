"""
Song ETL Pipeline with Text Mining and NLP (S3 Data Lake -> CancionETL).

Performs:
1. Extraction of the generated songs CSV catalog from Amazon S3.
2. Parallel in-memory (RAM) download of the generated lyrics (.txt).
3. Automatic language detection (`langdetect`), lexicon-based emotional polarity
   analysis, and topic classification via TF-IDF + LinearSVC (`joblib`).
4. Bulk load into the `cancion` table of `CancionETL` on Amazon RDS.
"""

from concurrent.futures import ThreadPoolExecutor
import os

import boto3
import joblib
from langdetect import LangDetectException, detect
import pandas as pd
from sqlalchemy import create_engine

# ── AWS S3 and RDS Configuration ─────────────────────────────────────────────
S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "music-project-ia")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-2")
s3_client = boto3.client("s3", region_name=AWS_REGION)

DB_HOST = os.environ.get("DB_HOST", "seal-users.c180so2u4aci.us-east-2.rds.amazonaws.com")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASSWORD", "********")

DESTINO_URI = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/CancionETL"

print("[INFO] Conectando al Data Warehouse de Destino en AWS RDS...")
engine_destino = create_engine(DESTINO_URI)

# ── Loading Local Machine Learning (NLP) Models ──────────────────────────────
print("[INFO] Buscando y cargando modelos de Inteligencia Artificial locales...")
DIR_DEL_SCRIPT = os.path.dirname(os.path.abspath(__file__)) if "__file__" in locals() else os.getcwd()
CARPETA_MODELS = os.path.join(DIR_DEL_SCRIPT, "models")

vectorizer_path = os.path.join(CARPETA_MODELS, "tfidf_vectorizer.joblib")
topic_path = os.path.join(CARPETA_MODELS, "svm_topic_classifier.joblib")

AFFINITY_LEXICON = {
    "feliz": 1,
    "alegría": 2,
    "amor": 2,
    "fiesta": 1,
    "bailar": 1,
    "ganar": 1,
    "gol": 2,
    "triste": -1,
    "llorar": -2,
    "dolor": -1,
    "soledad": -2,
    "ira": -1,
    "perder": -1,
}

try:
    vectorizer = joblib.load(vectorizer_path)
    topic_classifier = joblib.load(topic_path)
    print(f"[ÉXITO] Modelos cargados correctamente desde: {CARPETA_MODELS}")
except Exception as e:
    print(f"[ERROR CRÍTICO] Falló la carga de modelos. Ejecuta 'entrenar_modelo.py'. Detalle: {e}")
    raise


def analyze_sentiment_as_genre(text: str) -> str:
    """Determine the emotional polarity of the text and map it as an analytical genre."""
    tokens = text.lower().split()
    score = sum(AFFINITY_LEXICON.get(token, 0) for token in tokens)

    if score > 1:
        return "Positivo / Energético"
    if score < -1:
        return "Negativo / Melancólico"
    return "Neutro / Académico"


def procesar_cancion_individual(row_data: tuple) -> dict | None:
    """Download a lyrics file from S3 and extract its analytical features in RAM."""
    idx_simulado, cognito_id, ruta_letra = row_data

    if pd.isna(ruta_letra) or str(ruta_letra).strip() == "":
        return None

    clean_key = str(ruta_letra).strip().lstrip("/")

    try:
        response = s3_client.get_object(Bucket=S3_BUCKET_NAME, Key=clean_key)
        raw_text = response["Body"].read().decode("utf-8")

        if not raw_text.strip():
            return None

        try:
            idioma = detect(raw_text)
        except LangDetectException:
            idioma = "unknown"

        genero_sentimiento = analyze_sentiment_as_genre(raw_text)
        text_vectorized = vectorizer.transform([raw_text])
        tema_predicho = topic_classifier.predict(text_vectorized)[0]

        return {
            "duracion": int(180 + (idx_simulado * 10)),
            "idioma": str(idioma).strip(),
            "tema": str(tema_predicho).strip(),
            "genero": str(genero_sentimiento).strip(),
            "id_autor": str(cognito_id).strip(),
        }
    except Exception as e:
        print(f"[WARNING] Error procesando archivo S3 ({clean_key}): {e}")
        return None


def pipeline_nlp_masivo(df_origen: pd.DataFrame) -> pd.DataFrame:
    """Orchestrate parallel NLP feature extraction using a thread pool."""
    registros = [
        (i, row["cognito_id"], row["ruta_letra"])
        for i, row in df_origen.iterrows()
    ]

    print(f"\n[Fase T] Iniciando minería paralela para {len(registros)} canciones...")
    resultados_finales = []

    with ThreadPoolExecutor(max_workers=15) as executor:
        for resultado in executor.map(procesar_cancion_individual, registros):
            if resultado:
                resultados_finales.append(resultado)

    return pd.DataFrame(resultados_finales)


def cargar_canciones_to_rds(df_resultado: pd.DataFrame) -> None:
    """Load the structured DataFrame into the `cancion` table on RDS PostgreSQL."""
    if df_resultado.empty:
        print("[AVISO] El DataFrame está vacío. No hay datos que registrar.")
        return

    print("\n[Fase L] Iniciando proceso de carga masiva en AWS RDS...")
    df_cancion_final = df_resultado[["duracion", "idioma", "tema", "genero", "id_autor"]]

    try:
        print(f"-> Insertando {len(df_cancion_final)} registros analíticos en la tabla 'cancion'...")
        df_cancion_final.to_sql(
            name="cancion",
            con=engine_destino,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=1000,
        )
        print("[ETL FIN] ¡Proceso de canciones completado exitosamente sin errores!")
    except Exception as e:
        print(f"[ERROR CRÍTICO] Falló la inserción masiva en el Data Warehouse: {e}")


if __name__ == "__main__":
    URL_CSV = f"https://{S3_BUCKET_NAME}.s3.{AWS_REGION}.amazonaws.com/DataLakeCanciones/option_one.csv"
    print(f"[Fase E] Extrayendo catálogo masivo desde: {URL_CSV}")
    df_inicial = pd.read_csv(URL_CSV)

    df_canciones_features = pipeline_nlp_masivo(df_inicial)
    cargar_canciones_to_rds(df_canciones_features)
