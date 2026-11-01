"""
Inyector incremental de interacciones sintéticas (Fase 2: +1,000,000 de filas).

Respeta la integridad referencial leyendo los catálogos existentes en `UsersETL`,
`CancionETL` e `Interacciones`, e inyecta nuevos eventos continuando desde el
último `id_interaccion` mediante `COPY` nativo.
"""

import io
import os
import random
import time

import pandas as pd
import psycopg2
from sqlalchemy import create_engine, text

# ── Configuración de Conexiones (AWS RDS) ────────────────────────────────────
DB_HOST = os.environ.get("DB_HOST", "seal-users.c180so2u4aci.us-east-2.rds.amazonaws.com")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASSWORD", "*******")

URI_USUARIOS = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/UsersETL"
URI_CANCIONES = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/CancionETL"
URI_INTERACCIONES = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/Interacciones"

engine_usr = create_engine(URI_USUARIOS)
engine_can = create_engine(URI_CANCIONES)
engine_int = create_engine(URI_INTERACCIONES)


def generar_segundo_millon_interacciones(n_total: int = 1_000_000, lote_size: int = 200_000) -> None:
    """Inyecta un nuevo bloque de interacciones simulando un cambio en el patrón de escucha."""
    print(f"\n[Fase 2] Iniciando generación de {n_total:,} nuevas interacciones...")
    t0 = time.time()

    with engine_usr.connect() as conn:
        ids_usuarios = pd.read_sql(text("SELECT id_usuario FROM usuario;"), con=conn)["id_usuario"].values
    with engine_can.connect() as conn:
        ids_canciones = pd.read_sql(text("SELECT id_cancion FROM cancion;"), con=conn)["id_cancion"].values
    with engine_int.connect() as conn:
        ids_fechas = pd.read_sql(text("SELECT id_fecha FROM fecha;"), con=conn)["id_fecha"].values
        ids_dispositivos = pd.read_sql(
            text("SELECT id_dispositivo FROM dispositivo;"), con=conn
        )["id_dispositivo"].values

    with engine_int.connect() as conn:
        res = conn.execute(text("SELECT COALESCE(MAX(id_interaccion), 0) FROM interacciones;")).fetchone()
        id_inicial = res[0] + 1
    print(f"    -> El último ID en la BD es {res[0]}. Iniciaremos en id_interaccion = {id_inicial}")

    conn = psycopg2.connect(URI_INTERACCIONES)
    conn.autocommit = True
    cur = conn.cursor()

    total_insertado = 0
    lote_n = 1
    id_actual = id_inicial

    try:
        while total_insertado < n_total:
            t_lote = time.time()
            filas = []

            for _ in range(lote_size):
                tiempo_reproduccion = random.randint(45, 400)
                dio_like = random.random() < 0.65
                dio_dislike = random.random() < 0.05
                descargada = random.random() < 0.40

                filas.append((
                    id_actual,
                    int(random.choice(ids_fechas)),
                    int(random.choice(ids_dispositivos)),
                    str(random.choice(ids_usuarios)),
                    str(random.choice(ids_canciones)),
                    tiempo_reproduccion,
                    "true" if dio_like else "false",
                    "true" if dio_dislike else "false",
                    "true" if descargada else "false",
                ))
                id_actual += 1

            f_buffer = io.StringIO()
            for r in filas:
                f_buffer.write("\t".join(map(str, r)) + "\n")
            f_buffer.seek(0)

            cur.copy_from(
                f_buffer,
                "interacciones",
                sep="\t",
                columns=(
                    "id_interaccion", "id_fecha", "id_dispositivo", "id_usuario", "id_cancion",
                    "tiempo_reproduccion", "dio_like", "dio_dislike", "descargada",
                ),
            )

            total_insertado += lote_size
            print(
                f"    [Lote #{lote_n}] {lote_size:,} filas insertadas en {time.time() - t_lote:.1f}s "
                f"| Acumulado: {total_insertado:,}"
            )
            lote_n += 1
    finally:
        cur.close()
        conn.close()

    print(f"\n[OK] ¡Segundo millón inyectado con éxito en {(time.time() - t0) / 60:.1f} minutos!")


if __name__ == "__main__":
    print("=" * 60)
    print(" INYECTOR INCREMENTAL — FASE 2 (1,000,000 NUEVAS FILAS)")
    print("=" * 60)
    generar_segundo_millon_interacciones(n_total=1_000_000, lote_size=250_000)
