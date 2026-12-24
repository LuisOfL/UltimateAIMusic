import flet as ft
from theme import ACCENT_PRIMARY, ACCENT_SECONDARY, ACCENT_SOFT, BG_PRIMARY, BG_SURFACE, BORDER_SUBTLE


def option_two_view(page: ft.Page):

    header = ft.Container(
        padding=ft.padding.only(left=20, right=20, top=16, bottom=4),
        content=ft.Row(
            controls=[
                ft.Container(
                    on_click=lambda e: page.go("/add"),
                    ink=True,
                    border_radius=ft.border_radius.all(10),
                    padding=ft.padding.all(8),
                    bgcolor=ft.Colors.with_opacity(0.07, ft.Colors.WHITE),
                    content=ft.Icon(ft.Icons.ARROW_BACK_IOS_ROUNDED, color=ft.Colors.WHITE, size=18),
                ),
                ft.Container(width=12),
                ft.Column(
                    spacing=1,
                    controls=[
                        ft.Text("Texto libre", size=18, weight=ft.FontWeight.W_700, color=ft.Colors.WHITE),
                        ft.Text("Escribe el contenido educativo", size=12, color=ft.Colors.with_opacity(0.4, ft.Colors.WHITE)),
                    ],
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    text_area = ft.TextField(
        multiline=True,
        min_lines=6,
        max_lines=10,
        hint_text="Escribe o pega aquí el texto educativo que quieres convertir en canción...",
        hint_style=ft.TextStyle(color=ft.Colors.with_opacity(0.3, ft.Colors.WHITE)),
        border_color=ft.Colors.with_opacity(0.15, ft.Colors.WHITE),
        focused_border_color=ACCENT_PRIMARY,
        color=ft.Colors.WHITE,
        bgcolor=BG_SURFACE,
        border_radius=ft.border_radius.all(14),
        text_size=14,
    )

    char_count = ft.Text("0 caracteres", size=11, color=ft.Colors.with_opacity(0.3, ft.Colors.WHITE))

    def on_text_change(e):
        char_count.value = f"{len(text_area.value or '')} caracteres"
        page.update()

    text_area.on_change = on_text_change

    estilo_dropdown = ft.Dropdown(
        label="Estilo musical",
        value="pop",
        options=[
            ft.dropdown.Option("pop", "🎵 Pop educativo"),
            ft.dropdown.Option("rap", "🎤 Rap / Hip-hop"),
            ft.dropdown.Option("clasica", "🎼 Clásica"),
            ft.dropdown.Option("folk", "🪕 Folk / Acústico"),
        ],
        border_color=BORDER_SUBTLE,
        focused_border_color=ACCENT_SECONDARY,
        color=ft.Colors.WHITE,
        bgcolor=BG_SURFACE,
        border_radius=ft.border_radius.all(12),
    )

    info_card = ft.Container(
        padding=ft.padding.all(14),
        border_radius=ft.border_radius.all(12),
        bgcolor=ft.Colors.with_opacity(0.1, ACCENT_SECONDARY),
        border=ft.border.all(1, ft.Colors.with_opacity(0.25, ACCENT_SECONDARY)),
        content=ft.Row(
            controls=[
                ft.Icon(ft.Icons.INFO_OUTLINE_ROUNDED, color=ACCENT_SECONDARY, size=16),
                ft.Container(width=8),
                ft.Text(
                    "Esta función estará disponible próximamente.",
                    size=12,
                    color=ft.Colors.with_opacity(0.75, ft.Colors.WHITE),
                    expand=True,
                ),
            ]
        ),
    )

    btn_generar = ft.Container(
        border_radius=ft.border_radius.all(12),
        bgcolor=ACCENT_PRIMARY,
        padding=ft.padding.symmetric(vertical=14),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
            controls=[
                ft.Icon(ft.Icons.AUTO_AWESOME_ROUNDED, color=ft.Colors.WHITE, size=20),
                ft.Text("Generar canción", color=ft.Colors.WHITE, weight=ft.FontWeight.W_700, size=14),
            ],
        ),
        opacity=0.5,
    )

    body = ft.Column(
        controls=[
            header,
            ft.Container(
                padding=ft.padding.symmetric(horizontal=20),
                content=ft.Column(
                    spacing=14,
                    controls=[
                        ft.Container(height=4),
                        ft.Text("Contenido", size=14, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
                        text_area,
                        ft.Row(
                            alignment=ft.MainAxisAlignment.END,
                            controls=[char_count],
                        ),
                        ft.Text("Estilo", size=14, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
                        estilo_dropdown,
                        info_card,
                        btn_generar,
                        ft.Container(height=12),
                    ],
                ),
            ),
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
        route="/option_two",
        controls=[main],
        bgcolor=BG_PRIMARY,
        padding=0,
    )