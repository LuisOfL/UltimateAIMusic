# Options & Settings Views (`fronted/views/options/`)

This module manages user profile details, application settings, and secure session termination.

---

## Module Files

| File | Flet Route | Description |
| :--- | :--- | :--- |
| `settings.py` | `/settings` | Displays active account information from `page.client_storage` (`username`, `cognito_id`), configuration options, and a `Sign Out` button that clears local session storage and navigates to `/login`. |
