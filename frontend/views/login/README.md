# Authentication Views (`fronted/views/login/`)

This module manages user sign-in and new student registration, integrated with the backend authentication endpoints (`backend/login.py`).

---

## Module Files

| File | Flet Route | Backend Endpoint | Description |
| :--- | :--- | :--- | :--- |
| `login.py` | `/login` | `POST /login` | Sign-in form validating credentials against **Amazon Cognito**, storing tokens and IDs in `page.client_storage`, and redirecting to `/home`. |
| `register.py` | `/register` | `POST /registro` | Full registration form capturing credentials, demographic information (age, gender, location), and academic profile (education level and institution) for downstream analytics in the Data Warehouse. |

---

## Captured Registration Fields (`register.py`)

In addition to the email and password required by Amazon Cognito, registration captures:
- **Full Name** (`name`)
- **Birthdate** (`birthdate`) and **Age** (`age`)
- **Gender** (`gender`)
- **Country / State of Residence** (`location`)
- **Education Level** (`education_level`) and **Institution** (`institution`)

These attributes are persisted in the transactional `Users` database and subsequently standardized by the `DWH/ETLUsuarios.py` pipeline into the `dim_ubicacion` and `dim_educacion` dimensions of the OLAP model.
