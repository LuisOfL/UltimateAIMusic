"""
Servicio de ingesta de telemetría en tiempo real hacia Amazon RDS PostgreSQL (Interacciones).
"""

from datetime import datetime
import os

from fastapi import HTTPException
import psycopg2
from pydantic import BaseModel

# ── Parámetros de conexión a la base de datos de Interacciones (AWS RDS) ─────
DB_PARAMS = {
    "host": os.environ.get("DB_HOST", "seal-users.c180so2u4aci.us-east-2.rds.amazonaws.com"),
    "database": os.environ.get("DB_INTERACCIONES_NAME", "Interacciones"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "Nomelase123+"),
    "port": os.environ.get("DB_PORT", "5432"),
}


class ContextoDispositivo(BaseModel):
    """Metadatos del dispositivo desde donde se emite el evento."""

    dispositivo: str
    sistema_operativo: str
    idioma: str
    tipo_conexion: str


class PayloadTelemetria(BaseModel):
    """Esquema del evento de interacción capturado en el cliente."""

    id_usuario: str
    id_cancion: str
    tipo_evento: str
    contexto_dispositivo: ContextoDispositivo
    segundos_escuchados: float = 0.0


def procesar_e_insertar_metrica(data: PayloadTelemetria) -> dict:
    """
    Registra un evento de telemetría (reproducción, like, dislike, descarga)
    en las tablas transaccionales `fecha`, `dispositivo` e `interacciones`.
    """
    conn = None
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        conn.autocommit = True

        cursor = conn.cursor()
        ahora = datetime.utcnow()

        # 1. Dimensión Temporal (fecha)
        id_fecha = int(ahora.strftime("%Y%m%d%H%M%S"))
        cursor.execute(
            """
            INSERT INTO fecha (id_fecha, fecha, hora, dia, mes, anio)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (id_fecha) DO NOTHING;
            """,
            (id_fecha, ahora.date(), ahora.time(), ahora.day, ahora.month, ahora.year),
        )

        # 2. Dimensión Física (dispositivo)
        id_dispositivo = int(ahora.timestamp() * 1000) & 0x7FFFFFFF
        cursor.execute(
            """
            INSERT INTO dispositivo (
                id_dispositivo, tipo_dispositivo, sistema_operativo,
                idioma_dispositivo, tipo_conexion
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (id_dispositivo) DO NOTHING;
            """,
            (
                id_dispositivo,
                data.contexto_dispositivo.dispositivo,
                data.contexto_dispositivo.sistema_operativo,
                data.contexto_dispositivo.idioma,
                data.contexto_dispositivo.tipo_conexion,
            ),
        )

        # 3. Mapeo de banderas analíticas
        tiempo_reproduccion = int(data.segundos_escuchados)
        dio_like = data.tipo_evento == "like"
        dio_dislike = data.tipo_evento == "dislike"
        descargada = data.tipo_evento == "descarga"

        # 4. Inserción en tabla de hechos transaccional (interacciones)
        cursor.execute(
            """
            INSERT INTO interacciones (
                id_fecha, id_dispositivo, id_usuario, id_cancion, tipo_evento,
                tiempo_reproduccion, dio_like, descargada, dio_dislike
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                id_fecha,
                id_dispositivo,
                data.id_usuario,
                data.id_cancion,
                data.tipo_evento,
                tiempo_reproduccion,
                dio_like,
                descargada,
                dio_dislike,
            ),
        )

        cursor.close()
        print(f"✅ Datos de telemetría guardados en RDS para la canción: {data.id_cancion}")
        return {
            "status": "success",
            "message": "Telemetría guardada y confirmada en AWS RDS",
        }

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"❌ [ERROR EN AWS RDS]: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Fallo de persistencia en RDS: {str(e)}",
        )
    finally:
        if conn:
            conn.close()
