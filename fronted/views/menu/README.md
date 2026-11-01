# Vistas del Menú Principal y Reproductor (`fronted/views/menu/`)

Contiene las vistas centrales de consumo de contenido musical educativo, búsqueda y captura de telemetría en tiempo real.

---

## Archivos del Módulo

| Archivo | Ruta Flet | Descripción |
| :--- | :--- | :--- |
| `home.py` | `/home` | Feed principal estilo **Pinterest** (2 columnas asimétricas) que carga el catálogo desde S3/RDS, consulta recomendaciones personalizadas para el usuario activo (`cognito_id`) y permite filtrar por categorías académicas. |
| `song.py` | `/song/{index}` | Reproductor de audio dedicado con controles de reproducción, barra de progreso interactiva, descarga de pistas desde Amazon S3 y **hilos de telemetría** en segundo plano. |
| `search.py` | `/search` | Buscador interactivo en tiempo real que filtra canciones por título, materia educativa, artista de referencia o género musical. |

---

## Sistema de Telemetría en Tiempo Real (`song.py`)

El reproductor implementa dos flujos de telemetría que alimentan la base de datos `Interacciones` a través del backend (`backend/telemetria.py`):

1. **Telemetría de Reproducción (`POST /telemetria/reproduccion`)**:
   - Mide los segundos reales reproducidos (`segundos_escuchados`) mediante un hilo en segundo plano mientras el audio está activo.
   - Calcula el `porcentaje_completado` respecto a la duración total de la pista.
   - Determina automáticamente si ocurrió un salto temprano (`fue_saltada = True` cuando el usuario abandona o cambia de canción antes de completar el umbral de escucha).
2. **Telemetría de Reacción (`POST /telemetria/interaccion`)**:
   - Registra eventos explícitos de `like`, `dislike` y `share` con su marca de tiempo exacta, evitando duplicados mediante restricciones `UNIQUE` en PostgreSQL.

