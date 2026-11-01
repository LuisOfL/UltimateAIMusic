# Vistas de Autenticación (`fronted/views/login/`)

Módulo responsable del inicio de sesión y del registro de nuevos estudiantes, conectado con los endpoints de autenticación del backend (`backend/login.py`).

---

## Archivos del Módulo

| Archivo | Ruta Flet | Endpoint Backend | Descripción |
| :--- | :--- | :--- | :--- |
| `login.py` | `/login` | `POST /login` | Formulario de acceso con validación de credenciales contra **Amazon Cognito**, almacenamiento de sesión en `page.client_storage` y redirección automática a `/home`. |
| `register.py` | `/register` | `POST /registro` | Formulario de registro completo que captura credenciales, datos demográficos (edad, género, ubicación) y perfil educativo (nivel de estudios e institución) para alimentar el modelo analítico y el Data Warehouse. |

---

## Campos Capturados en el Registro (`register.py`)

Además del correo y contraseña requeridos por Amazon Cognito, el registro solicita:
- **Nombre completo** (`name`)
- **Fecha de nacimiento** (`birthdate`) y **Edad** (`age`)
- **Género** (`gender`)
- **País / Ciudad de residencia** (`location`)
- **Nivel educativo** (`education_level`) e **Institución educativa** (`institution`)

Estos atributos son almacenados en la base de datos transaccional `Users` y posteriormente normalizados por el pipeline `DWH/ETLUsuarios.py` hacia las dimensiones `dim_ubicacion` y `dim_educacion` del modelo OLAP.

