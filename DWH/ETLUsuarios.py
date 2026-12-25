"""
User ETL Pipeline (Users OLTP -> UsersETL Staging).

Performs:
1. Extraction from the transactional `usuarios` table on Amazon RDS.
2. String cleaning, exact age calculation, and age-range segmentation.
3. Fuzzy geographic standardization (Fuzzy Matching with RapidFuzz + pycountry)
   for countries, states/provinces, and continents.
4. Structured load into the `ubicacion` and `usuario` tables of `UsersETL`.
"""

import os
import unicodedata

import numpy as np
import pandas as pd
import pycountry
import pycountry_convert
from rapidfuzz import fuzz, process
from sqlalchemy import create_engine, text

# ── Connection Configuration ─────────────────────────────────────────────────
DB_HOST = os.environ.get("DB_HOST", "seal-users.c180so2u4aci.us-east-2.rds.amazonaws.com")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASSWORD", "*******")

ORIGEN_URI = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/Users"
DESTINO_URI = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/UsersETL"

engine_origen = create_engine(ORIGEN_URI)
engine_destino = create_engine(DESTINO_URI)

# ── Geographic Catalogs for Fuzzy Matching ───────────────────────────────────
CONTINENT_MAP = {
    "AF": "África",
    "AS": "Asia",
    "EU": "Europa",
    "NA": "América del Norte",
    "SA": "América del Sur",
    "OC": "Oceanía",
    "AN": "Antártida",
}


def normalizar(texto: str) -> str:
    """Remove accents, convert to lowercase, and strip leading/trailing whitespace."""
    texto = str(texto).strip().lower()
    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )


PAISES_NORM = {normalizar(c.name): c.name for c in pycountry.countries}

ESTADOS_POR_ISO: dict[str, list[str]] = {}
for sub in pycountry.subdivisions:
    ESTADOS_POR_ISO.setdefault(sub.country_code, []).append(sub.name)

ESTADOS_NORM = {
    iso: {normalizar(e): e for e in estados}
    for iso, estados in ESTADOS_POR_ISO.items()
}


def corregir_pais(pais: str) -> str:
    """Fix typographical variations in country names using WRatio distance."""
    pais_norm = normalizar(pais)
    match = process.extractOne(pais_norm, PAISES_NORM.keys(), scorer=fuzz.WRatio)
    if match and match[1] >= 80:
        return PAISES_NORM[match[0]]
    return pais


def corregir_estado(row: pd.Series) -> str:
    """Normalize the state or administrative subdivision according to the country's ISO code."""
    pais_obj = pycountry.countries.get(name=row["country"])
    if not pais_obj:
        return row["state"]
    catalogo = ESTADOS_NORM.get(pais_obj.alpha_2)
    if not catalogo:
        return row["state"]
    match = process.extractOne(normalizar(row["state"]), catalogo.keys(), scorer=fuzz.WRatio)
    if match and match[1] >= 10:
        return catalogo[match[0]]
    return row["state"]


def obtener_continente(pais: str) -> str:
    """Infer the continent from the standardized country name."""
    if pd.isna(pais) or str(pais).strip() == "":
        return "Desconocido"
    try:
        obj = pycountry.countries.search_fuzzy(str(pais).strip())[0]
        code = pycountry_convert.country_alpha2_to_continent_code(obj.alpha_2)
        return CONTINENT_MAP.get(code, "Desconocido")
    except Exception:
        return "Desconocido"


def extraer_usuarios() -> pd.DataFrame:
    """Extract raw records from the transactional `usuarios` table."""
    print("[Fase E] Extrayendo datos desde la base de datos origen (Users)...")
    query = text(
        'SELECT cognito_id, email, username, birthdate, country, state, created_at '
        'FROM "usuarios";'
    )
    with engine_origen.connect() as conn:
        resultado = conn.execute(query)
        return pd.DataFrame(resultado.fetchall(), columns=resultado.keys())


def transformar_usuarios(df: pd.DataFrame) -> pd.DataFrame:
    """Clean strings, calculate age/age range, and normalize locations."""
    print("[Fase T] Limpiando campos, calculando edades y normalizando ubicaciones...")
    for col in ["cognito_id", "email", "username", "birthdate", "country", "state"]:
        df[col] = df[col].astype(str).str.lower().str.strip()

    df["birthdate"] = pd.to_datetime(df["birthdate"])
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce").fillna(pd.Timestamp.now())

    hoy = pd.Timestamp.now()
    df["edad"] = (
        hoy.year
        - df["birthdate"].dt.year
        - (
            (hoy.month < df["birthdate"].dt.month)
            | ((hoy.month == df["birthdate"].dt.month) & (hoy.day < df["birthdate"].dt.day))
        )
    )

    df["rango_edad"] = pd.cut(
        df["edad"],
        bins=[0, 12, 17, 24, 34, 44, 54, 64, 120],
        labels=[
            "Niño",
            "Adolescente",
            "Joven",
            "Adulto Joven",
            "Adulto",
            "Adulto Maduro",
            "Adulto Mayor",
            "Tercera Edad",
        ],
        include_lowest=True,
    )

    df["membresia"] = np.random.choice(["normal", "premium"], size=len(df))
    df["country"] = df["country"].apply(corregir_pais)
    df["state"] = df.apply(corregir_estado, axis=1)
    df["continent"] = df["country"].apply(obtener_continente)
    return df


def cargar_datos_to_rds(df_origen: pd.DataFrame) -> None:
    """Insert location dimensions and the user catalog into `UsersETL`."""
    print("[Fase L] Iniciando carga masiva en AWS RDS (UsersETL)...")

    df_ubi = (
        df_origen[["continent", "country", "state"]]
        .drop_duplicates()
        .rename(columns={"continent": "continente", "country": "pais", "state": "estado"})
    )
    for col in ["continente", "pais", "estado"]:
        df_ubi[col] = df_ubi[col].astype(str).str.strip()

    print(f"-> Insertando {len(df_ubi)} ubicaciones...")
    df_ubi.to_sql(
        "ubicacion",
        con=engine_destino,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=500,
    )

    print("-> Sincronizando llaves primarias de ubicación...")
    with engine_destino.connect() as conn:
        df_ubi_db = pd.read_sql(
            text("SELECT id_ubicacion, continente, pais, estado FROM ubicacion;"),
            con=conn,
        )

    df_map = df_origen.rename(
        columns={"continent": "continente", "country": "pais", "state": "estado"}
    )
    df_merged = pd.merge(df_map, df_ubi_db, on=["continente", "pais", "estado"])

    df_usuario = pd.DataFrame({
        "id_usuario": df_merged["cognito_id"].astype(str).str.strip(),
        "nombre": df_merged["username"].astype(str).str.strip(),
        "edad": df_merged["edad"].astype("Int64"),
        "rango_edad": df_merged["rango_edad"].astype(str).str.strip(),
        "tipo_membresia": df_merged["membresia"].astype(str).str.strip(),
        "created_at": pd.to_datetime(df_merged["created_at"]),
        "id_ubicacion": df_merged["id_ubicacion"].astype(int),
    })

    print(f"-> Insertando {len(df_usuario)} usuarios...")
    df_usuario.to_sql(
        "usuario",
        con=engine_destino,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=1000,
    )

    print("[ETL FIN] ¡Proceso de usuarios completado exitosamente!")


if __name__ == "__main__":
    df_raw = extraer_usuarios()
    df_clean = transformar_usuarios(df_raw)
    cargar_datos_to_rds(df_clean)
