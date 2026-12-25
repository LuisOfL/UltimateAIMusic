import flet as ft
from theme import ACCENT_PRIMARY, BG_SURFACE, BORDER_SUBTLE

"""
Shared component: dynamic session-based top bar
"""

def top_bar(page: ft.Page):
    # Check if there is a logged-in user in local storage
    usuario_logeado = page.client_storage.get("cognito_id")

    if usuario_logeado:
        # If logged in, show a sleek button to their profile
        boton_sesion = ft.TextButton(
            content=ft.Row(
                spacing=6,
                controls=[
                    ft.Icon(ft.Icons.ACCOUNT_CIRCLE_ROUNDED, color=ACCENT_PRIMARY, size=20),
                    ft.Text("Mi Perfil", color=ft.Colors.WHITE, size=14, weight=ft.FontWeight.W_600),
                ]
            ),
            on_click=lambda e: page.go("/profile"), # Redirects to the profile view
        )
    else:
        # If guest, show the classic login button
        boton_sesion = ft.TextButton(
            "Iniciar sesión",
            on_click=lambda e: page.go("/login"),
            style=ft.ButtonStyle(
                color=ft.Colors.WHITE,
            ),
        )

    return ft.Container(
        padding=ft.padding.only(left=20, right=20, top=15, bottom=10),
        bgcolor=BG_SURFACE,
        border=ft.border.only(
            bottom=ft.BorderSide(
                1,
                BORDER_SUBTLE
            )
        ),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Text(
                    "SealMusic",
                    size=20,
                    weight=ft.FontWeight.W_700,
                    color=ft.Colors.WHITE,
                ),
                boton_sesion, # Dynamically rendered based on session state
            ],
        ),
    )