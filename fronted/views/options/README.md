# Vistas de Opciones y Configuración (`fronted/views/options/`)

Módulo encargado de la gestión del perfil de usuario, preferencias de la aplicación y cierre seguro de sesión.

---

## Archivos del Módulo

| Archivo | Ruta Flet | Descripción |
| :--- | :--- | :--- |
| `settings.py` | `/settings` | Muestra la información de la cuenta activa almacenada en `page.client_storage` (`username`, `cognito_id`), opciones de configuración de la cuenta y el botón de cierre de sesión (`Cerrar Sesión`) que limpia el almacenamiento local y redirige a `/login`. |

