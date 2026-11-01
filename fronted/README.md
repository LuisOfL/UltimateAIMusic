# Frontend — Aplicación Cliente en Flet (`fronted/`)

Interfaz gráfica multiplataforma (Desktop / Web / Mobile) construida con **Flet** (Flutter para Python) para la plataforma **SealMusic (EduSong)**. Permite a los estudiantes autenticarse, explorar un feed musical educativo con recomendaciones personalizadas, reproducir canciones con telemetría en tiempo real y generar nuevas canciones de estudio mediante IA.

---

## Estructura del Directorio

```text
fronted/
├── main.py                 # Punto de entrada principal y enrutador de vistas (Flet Router)
├── requirements.txt        # Dependencias del cliente (flet, requests, boto3, librosa, etc.)
└── views/                  # Paquete de vistas organizadas por módulo funcional
    ├── add/                # Vistas de creación de canciones (PDF+MP3, Texto Libre, Grabación de Voz)
    ├── login/              # Vistas de autenticación (Inicio de sesión y Registro con Cognito)
    ├── menu/               # Vistas principales (Feed Home, Reproductor con telemetría, Búsqueda)
    └── options/            # Vistas de configuración, perfil de usuario y cierre de sesión
```

---

## Flujo de Navegación (`main.py`)

El enrutador central escucha los cambios de ruta en `page.on_route_change` y gestiona la pila `page.views`:

| Ruta | Módulo | Descripción |
| :--- | :--- | :--- |
| `/login` | `views/login/login.py` | Pantalla de inicio de sesión autenticada contra `/login` (AWS Cognito). |
| `/register` | `views/login/register.py` | Formulario de registro con perfil demográfico y educativo (`/registro`). |
| `/home` | `views/menu/home.py` | Feed estilo Pinterest de canciones educativas con recomendaciones e historial. |
| `/search` | `views/menu/search.py` | Buscador interactivo por título, género, artista o materia académica. |
| `/song/{index}` | `views/menu/song.py` | Reproductor de audio con descarga bajo demanda desde S3 y envío de telemetría. |
| `/add_options` | `views/add/add_selection.py` | Selector de modalidad para crear una nueva canción educativa con IA. |
| `/add` | `views/add/add_song.py` | Modalidad 1: Subir documento PDF de estudio + canción MP3 de referencia. |
| `/add_text` | `views/add/add_text.py` | Modalidad 2: Escribir apuntes en texto libre + seleccionar pista base. |
| `/add_voice` | `views/add/add_voice.py` | Modalidad 3: Grabar o subir la propia voz del usuario para clonación vocal. |
| `/settings` | `views/options/settings.py` | Ajustes de cuenta, visualización de perfil y cierre de sesión. |

---

## Almacenamiento de Sesión (`page.client_storage`)

Durante el inicio de sesión se persisten en `client_storage`:
- `access_token`: Token JWT devuelto por Amazon Cognito.
- `cognito_id`: UUID único del usuario autenticado (`sub`), utilizado para registrar telemetría y solicitar recomendaciones personalizadas al Data Warehouse.
- `username`: Nombre o correo del usuario activo.

---

## Ejecución

1. Asegúrate de que el servidor backend (`backend/main.py`) esté ejecutándose en `http://127.0.0.1:8000`.
2. Instala las dependencias e inicia la aplicación:

```bash
cd fronted
pip install -r requirements.txt
python main.py
```

