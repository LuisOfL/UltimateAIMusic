"""
Script de verificación rápida de registros en la base de datos `Interacciones` (AWS RDS).

Consulta el conteo total de interacciones y muestra los últimos 5 eventos registrados.
"""

import os
import psycopg2

DB_PARAMS = {
    "host": os.environ.get("DB_HOST", "seal-users.c180so2u4aci.us-east-2.rds.amazonaws.com"),
    "database": os.environ.get("DB_INTERACCIONES_NAME", "Interacciones"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "********"),
    "port": os.environ.get("DB_PORT", "5432"),
}


def verificar_telemetria() -> None:
    """Imprime el total de interacciones y las 5 filas más recientes."""
    conn = psycopg2.connect(**DB_PARAMS)
    try:
        with conn.cursor() as cursor:
            print(f"\nConectado a la base de datos: {DB_PARAMS['database']}\n")

            cursor.execute("SELECT COUNT(*) FROM interacciones;")
            total = cursor.fetchone()[0]
            print(f"Total de interacciones registradas: {total:,}")

            if total > 0:
                cursor.execute(
                    "SELECT * FROM interacciones ORDER BY id_interaccion DESC LIMIT 5;"
                )
                rows = cursor.fetchall()
                print("\nÚltimas 5 interacciones:")
                for row in rows:
                    print(row)
    finally:
        conn.close()


if __name__ == "__main__":
    verificar_telemetria()
