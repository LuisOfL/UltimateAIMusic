"""
Punto de entrada de la aplicación cliente multiplataforma SealMusic / EduSong (Flet).

Gestiona el enrutamiento declarativo entre las vistas de:
- `/splash_screen`: Pantalla de carga animada.
- `/`: Feed principal estilo Pinterest y reproductor con telemetría en tiempo real.
- `/login` y `/profile`: Autenticación con Amazon Cognito y perfil de usuario.
- `/add`, `/option_one`, `/option_two`, `/option_three`: Flujos de creación musical con IA.
- `/config`: Ajustes generales de la aplicación.
"""

import time

import flet as ft
from theme import BG_PRIMARY
from views.add.option_one import option_one_view
from views.add.option_three import option_three_view
from views.add.option_two import option_two_view
from views.login.login import login_view
from views.login.profile import profile_view
from views.menu.home import home_view
from views.menu.splashscreen import splash_view
from views.options.add import add_view
from views.options.config import config_view


def main(page: ft.Page):
    page.title = "EduSong — SealMusic"
    page.bgcolor = BG_PRIMARY

    def route_change(e):
        page.views.clear()

        if page.route == "/splash_screen":
            page.views.append(splash_view())
            page.update()
            time.sleep(2)
            page.go("/")

        elif page.route == "/":
            cognito_id = page.client_storage.get("cognito_id") or "Unknown-User"
            page.views.append(home_view(page, cognito_id=cognito_id))

        elif page.route == "/add":
            page.views.append(add_view(page))

        elif page.route == "/profile":
            page.views.append(profile_view(page))

        elif page.route == "/login":
            page.views.append(login_view(page))

        elif page.route == "/config":
            page.views.append(config_view(page))

        elif page.route == "/option_one":
            page.views.append(option_one_view(page))

        elif page.route == "/option_two":
            page.views.append(option_two_view(page))

        elif page.route == "/option_three":
            page.views.append(option_three_view(page))

        else:
            page.views.append(
                ft.View(
                    route="/404",
                    controls=[ft.Text("404 - No encontrado", color=ft.Colors.WHITE)],
                )
            )
        page.update()

    def view_pop(e):
        page.views.pop()
        top_view = page.views[-1]
        page.go(top_view.route)

    page.on_route_change = route_change
    page.on_view_pop = view_pop

    page.go("/splash_screen")


if __name__ == "__main__":
    ft.app(target=main)
