# UI View Packages (`fronted/views/`)

This directory groups all screens for the **SealMusic (EduSong)** application into four submodules organized by user workflow responsibility.

---

## Subdirectories

| Folder | Purpose |
| :--- | :--- |
| [`add/`](./add/README.md) | AI educational song creation flows (PDF + MP3, free text notes, and personal voice cloning). |
| [`login/`](./login/README.md) | Sign-in (`login.py`) and demographic/academic registration (`register.py`) screens. |
| [`menu/`](./menu/README.md) | Primary navigation: Pinterest-style feed (`home.py`), telemetry audio player (`song.py`), and search (`search.py`). |
| [`options/`](./options/README.md) | Application preferences, profile display, and sign-out handling (`settings.py`). |

---

## UI Design Conventions

- **Color Palette**: Dark theme (`#121212` / `#1E1E1E`) with vibrant purple accents (`ft.Colors.PURPLE_400`, `ft.Colors.DEEP_PURPLE_700`) and high-contrast typography.
- **Return Components**: Each view exports a factory function `*_view(page: ft.Page, ...)` returning an `ft.View` instance ready to be pushed to `page.views`.
- **Bottom Navigation Bar (`BottomAppBar`)**: Shared across primary views (`/home`, `/search`, `/add_options`, `/settings`) for responsive navigation without resetting the application state.
