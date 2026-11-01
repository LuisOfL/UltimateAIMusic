# Paquete de Vistas de Interfaz (`fronted/views/`)

Este directorio agrupa todas las pantallas de la aplicación **SealMusic (EduSong)** divididas en cuatro submódulos según su responsabilidad dentro del flujo de usuario.

---

## Subcarpetas

| Carpeta | Propósito |
| :--- | :--- |
| [`add/`](./add/README.md) | Flujos de creación de canciones educativas con IA (PDF + MP3, texto libre y clonación de voz propia). |
| [`login/`](./login/README.md) | Pantallas de inicio de sesión (`login.py`) y registro demográfico/académico (`register.py`). |
| [`menu/`](./menu/README.md) | Navegación principal: Feed estilo Pinterest (`home.py`), reproductor con telemetría (`song.py`) y buscador (`search.py`). |
| [`options/`](./options/README.md) | Ajustes de la aplicación, visualización de datos de sesión y cierre de sesión (`settings.py`). |

---

## Convenciones de Diseño UI

- **Paleta de colores**: Tema oscuro (`#121212` / `#1E1E1E`) con acentos en púrpura (`ft.Colors.PURPLE_400`, `ft.Colors.DEEP_PURPLE_700`) y tipografía blanca de alto contraste.
- **Componentes de retorno**: Cada vista exporta una función constructora `*_view(page: ft.Page, ...)` que devuelve una instancia de `ft.View` lista para insertarse en `page.views`.
- **Barra de navegación inferior (`BottomAppBar`)**: Compartida entre las vistas principales (`/home`, `/search`, `/add_options`, `/settings`) para permitir transiciones rápidas sin recargar el estado global.

