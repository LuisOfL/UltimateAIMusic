# Frontend — Flet Client Application (`fronted/`)

Cross-platform graphical user interface (Desktop / Web / Mobile) built with **Flet** (Flutter for Python) for the **SealMusic (EduSong)** platform. It enables students to authenticate, browse a personalized Pinterest-style educational music feed, play songs with real-time telemetry, and generate custom study songs powered by AI.

---

## Directory Structure

```text
fronted/
├── main.py                 # Application entry point and view router (Flet Router)
├── requirements.txt        # Client dependencies (flet, requests, boto3, librosa, etc.)
└── views/                  # View packages organized by functional domain
    ├── add/                # Song creation views (PDF+MP3, Free Text, Voice Recording)
    ├── login/              # Authentication views (Cognito Sign-In & Demographic Registration)
    ├── menu/               # Main navigation views (Feed Home, Telemetry Player, Search)
    └── options/            # Account settings, user profile, and session termination
```

---

## Route Map (`main.py`)

The central router listens for route transitions in `page.on_route_change` and manages the `page.views` navigation stack:

| Route | Module | Description |
| :--- | :--- | :--- |
| `/login` | `views/login/login.py` | Sign-in screen authenticated against the backend `/login` endpoint (AWS Cognito). |
| `/register` | `views/login/register.py` | Registration form capturing credentials, demographic, and educational profile data (`/registro`). |
| `/home` | `views/menu/home.py` | Pinterest-style feed of educational songs with recommendations, category filters, and history. |
| `/search` | `views/menu/search.py` | Interactive search filtering songs by title, genre, artist, or academic subject. |
| `/song/{index}` | `views/menu/song.py` | Dedicated audio player with on-demand S3 track streaming and background telemetry threads. |
| `/add_options` | `views/add/add_selection.py` | Card selector for choosing between the 3 educational song creation modes. |
| `/add` | `views/add/add_song.py` | **Mode 1 (PDF + MP3)**: Upload study document PDF + reference MP3 track. |
| `/add_text` | `views/add/add_text.py` | **Mode 2 (Free Text)**: Enter study notes/summaries and choose a genre template. |
| `/add_voice` | `views/add/add_voice.py` | **Mode 3 (Voice Cloning)**: Record or upload the student's own voice sample for XTTS cloning. |
| `/settings` | `views/options/settings.py` | Account settings, session profile view, and sign-out action. |

---

## Session Storage (`page.client_storage`)

During authentication, the following keys are persisted in `client_storage`:
- `access_token`: Signed JWT token issued by Amazon Cognito.
- `cognito_id`: Unique user UUID (`sub`), used to log telemetry events and fetch personalized recommendations from the Data Warehouse.
- `username`: Active user name or email address.

---

## Running the Client

1. Ensure the backend server (`backend/main.py`) is running on `http://127.0.0.1:8000`.
2. Install dependencies and start the application:

```bash
cd fronted
pip install -r requirements.txt
python main.py
```
