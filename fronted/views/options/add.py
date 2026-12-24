import flet as ft
from theme import (
    ACCENT_ERROR_SOFT,
    ACCENT_PRIMARY,
    ACCENT_SAGE,
    ACCENT_SECONDARY,
    ACCENT_SOFT,
    BG_ELEVATED,
    BG_PRIMARY,
    BG_SURFACE,
    BORDER_SUBTLE,
)
from views.menu.navbar import nav_bar

def add_view(page: ft.Page):
    # Verificamos si el usuario está logueado leyendo el almacenamiento local
    is_logged_in = page.client_storage.get("cognito_id") is not None

    header = ft.Container(
        padding=ft.padding.only(left=24, right=24, top=40, bottom=8),
        content=ft.Column(
            spacing=4,
            controls=[
                ft.Text("Crear", size=32, weight=ft.FontWeight.W_800, color=ft.Colors.WHITE),
                ft.Text(
                    "Elige cómo generar tu canción" if is_logged_in else "Inicia sesión para desbloquear las herramientas",
                    size=14,
                    color=ft.Colors.with_opacity(0.55, ft.Colors.WHITE) if is_logged_in else ACCENT_ERROR_SOFT,
                ),
            ],
        ),
    )

    # Estructura de la tarjeta que soporta el estado visual "Desactivado"
    def option_card(icon, title, subtitle, route, accent):
        if is_logged_in:
            card_bgcolor = BG_SURFACE
            card_opacity = 1.0
            icon_bgcolor = ft.Colors.with_opacity(0.16, accent)
            icon_color = accent
            on_click_action = lambda e: page.go(route)
            trailing_icon = ft.Icon(ft.Icons.ARROW_FORWARD_IOS_ROUNDED, color=ft.Colors.with_opacity(0.3, ft.Colors.WHITE), size=14)
        else:
            card_bgcolor = ft.Colors.with_opacity(0.02, ft.Colors.WHITE)
            card_opacity = 0.45
            icon_bgcolor = BG_ELEVATED
            icon_color = ft.Colors.with_opacity(0.4, ft.Colors.WHITE)
            on_click_action = lambda e: page.open(
                ft.SnackBar(
                    content=ft.Text("Esta función requiere iniciar sesión. Ve a 'Inicio' o al menú superior."),
                    bgcolor=BG_ELEVATED,
                )
            )
            trailing_icon = ft.Icon(ft.Icons.LOCK_OUTLINE_ROUNDED, color=ft.Colors.with_opacity(0.3, ft.Colors.WHITE), size=16)

        return ft.Container(
            margin=ft.margin.symmetric(horizontal=20),
            on_click=on_click_action,
            ink=is_logged_in,
            opacity=card_opacity,
            border_radius=ft.border_radius.all(16),
            border=ft.border.all(1, BORDER_SUBTLE if is_logged_in else ft.Colors.with_opacity(0.05, ft.Colors.WHITE)),
            bgcolor=card_bgcolor,
            padding=ft.padding.all(18),
            content=ft.Row(
                spacing=16,
                controls=[
                    ft.Container(
                        width=48,
                        height=48,
                        border_radius=ft.border_radius.all(12),
                        bgcolor=icon_bgcolor,
                        content=ft.Icon(icon, color=icon_color, size=24),
                    ),
                    ft.Container(
                        expand=True,
                        content=ft.Column(
                            spacing=2,
                            controls=[
                                ft.Text(title, size=15, weight=ft.FontWeight.W_700, color=ft.Colors.WHITE),
                                ft.Text(subtitle, size=12, color=ft.Colors.with_opacity(0.5, ft.Colors.WHITE)),
                            ],
                        )
                    ),
                    trailing_icon,
                ],
            ),
        )

    badge_new = ft.Container(
        margin=ft.margin.only(left=24),
        padding=ft.padding.symmetric(horizontal=10, vertical=4),
        border_radius=ft.border_radius.all(8),
        bgcolor=ft.Colors.with_opacity(0.14, ACCENT_PRIMARY) if is_logged_in else ft.Colors.with_opacity(0.05, ft.Colors.WHITE),
        content=ft.Text(
            "MÉTODOS DE CREACIÓN" if is_logged_in else "BLOQUEADO", 
            size=10, 
            color=ACCENT_SOFT if is_logged_in else ft.Colors.with_opacity(0.4, ft.Colors.WHITE), 
            weight=ft.FontWeight.W_700
        ),
    )

    body = ft.Column(
        controls=[
            header,
            ft.Container(height=12),
            badge_new,
            ft.Container(height=8),
            option_card(
                ft.Icons.PICTURE_AS_PDF_ROUNDED,
                "PDF + Canción base",
                "Sube un PDF y una pista MP3 para generar tu canción educativa",
                "/option_one",
                ACCENT_PRIMARY,
            ),
            ft.Container(height=12),
            option_card(
                ft.Icons.TEXT_SNIPPET_ROUNDED,
                "Texto libre",
                "Escribe o pega el contenido y compón la canción",
                "/option_two",
                ACCENT_SECONDARY,
            ),
            ft.Container(height=12),
            option_card(
                ft.Icons.MIC_ROUNDED,
                "Grabación de voz",
                "Graba tu explicación y transfórmala en una melodía educativa",
                "/option_three",
                ACCENT_SAGE,
            ),
            ft.Container(height=20),
        ],
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )

    main = ft.Container(
        content=body,
        expand=True,
        bgcolor=BG_PRIMARY,
    )

    return ft.View(
        route="/add",
        controls=[main, nav_bar(page, active="add")],
        bgcolor=BG_PRIMARY,
        padding=0,
    )