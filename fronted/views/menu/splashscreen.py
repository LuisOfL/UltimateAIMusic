import flet as ft
from theme import ACCENT_PRIMARY, ACCENT_SECONDARY, ACCENT_SOFT, BG_PRIMARY, BG_SURFACE, BORDER_SUBTLE

"""
Pantalla de carga animada con logo y barra de progreso estilizada
"""

def splash_view():

    # Notas musicales decorativas
    notas = ft.Row(
        alignment=ft.MainAxisAlignment.CENTER,
        controls=[
            ft.Text("♪", size=20, color=ft.Colors.with_opacity(0.28, ACCENT_SOFT)),
            ft.Text("♫", size=26, color=ft.Colors.with_opacity(0.45, ACCENT_PRIMARY)),
            ft.Text("♩", size=18, color=ft.Colors.with_opacity(0.28, ACCENT_SOFT)),
        ]
    )

    logo_icon = ft.Container(
        width=88,
        height=88,
        border_radius=ft.border_radius.all(24),
        bgcolor=BG_SURFACE,
        border=ft.border.all(1.5, BORDER_SUBTLE),
        content=ft.Icon(ft.Icons.MUSIC_NOTE_ROUNDED, size=42, color=ACCENT_PRIMARY),
    )

    titulo = ft.Text(
        "SealMusic",
        size=38,
        weight=ft.FontWeight.W_800,
        color=ft.Colors.WHITE,
        text_align=ft.TextAlign.CENTER,
    )

    subtitulo = ft.Text(
        "Aprendizaje a través de la música",
        size=14,
        color=ft.Colors.with_opacity(0.6, ft.Colors.WHITE),
        text_align=ft.TextAlign.CENTER,
    )

    barra = ft.ProgressBar(
        width=180,
        color=ACCENT_SECONDARY,
        bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.WHITE),
        border_radius=ft.border_radius.all(4),
    )

    version = ft.Text(
        "v1.0",
        size=11,
        color=ft.Colors.with_opacity(0.3, ft.Colors.WHITE),
    )

    main = ft.Container(
        expand=True,
        width=float("inf"),
        bgcolor=BG_PRIMARY,
        alignment=ft.alignment.center,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=16,
            controls=[
                notas,
                ft.Container(height=8),
                logo_icon,
                ft.Container(height=4),
                titulo,
                subtitulo,
                ft.Container(height=20),
                barra,
                ft.Container(height=40),
                version,
            ],
        ),
    )

    return ft.View(
        route="/splash_screen",
        controls=[main],
        bgcolor=BG_PRIMARY,
        padding=0,
    )