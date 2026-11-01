# Main Menu & Player Views (`fronted/views/menu/`)

This directory contains the primary views for discovering educational music, searching tracks, and tracking listening telemetry in real time.

---

## Module Files

| File | Flet Route | Description |
| :--- | :--- | :--- |
| `home.py` | `/home` | Main **Pinterest-style** feed (asymmetric 2-column layout) loading catalog tracks from S3/RDS, querying personalized recommendations for the active user (`cognito_id`), and filtering by subject categories. |
| `song.py` | `/song/{index}` | Dedicated audio player with playback controls, interactive progress slider, on-demand streaming from Amazon S3, and real-time **telemetry background threads**. |
| `search.py` | `/search` | Real-time search engine filtering songs by title, educational topic, reference artist, or musical genre. |

---

## Real-Time Telemetry System (`song.py`)

The audio player implements two telemetry streams that feed the `Interacciones` database through the backend (`backend/telemetria.py`):

1. **Playback Telemetry (`POST /telemetria/reproduccion`)**:
   - Tracks actual seconds listened (`segundos_escuchados`) via a background thread while playback is active.
   - Calculates `porcentaje_completado` against total track duration.
   - Automatically determines early skips (`fue_saltada = True` if the user leaves before passing the minimum listening threshold).
2. **Reaction Telemetry (`POST /telemetria/interaccion`)**:
   - Records explicit `like`, `dislike`, and `share` actions with exact timestamps, preventing duplicates via PostgreSQL `UNIQUE` constraints.
