"""Public login screen with in-memory prototype authentication."""

import flet as ft

import theme
from components.screen import CompactContext, Screen
from config import routes, settings
from state import AppState, StateContext
from ui.components.widgets import card


def _brand_panel(compact: bool) -> ft.Control:
    return ft.Container(
        expand=not compact,
        padding=theme.Space.L if compact else theme.Space.XXL,
        border_radius=theme.Radius.L,
        bgcolor=theme.Palette.NAVY,
        content=ft.Column(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            horizontal_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Image(src="uaa_logo.png", width=190 if compact else 230, height=68 if compact else 82, fit=ft.BoxFit.CONTAIN),
                ft.Column(
                    tight=True,
                    spacing=theme.Space.M,
                    controls=[
                        ft.Container(
                            padding=ft.Padding.symmetric(horizontal=theme.Space.M, vertical=theme.Space.S),
                            border_radius=theme.Radius.L,
                            bgcolor=theme.Palette.SLATE,
                            content=ft.Text("PLATAFORMA BIOMÉDICA", style=theme.Text.MICRO, weight=ft.FontWeight.W_600, color=theme.Palette.CYAN),
                        ),
                        ft.Text(
                            "Instrumentación biomédica" if compact else "Instrumentación clínica,\nconectada y clara.",
                            style=theme.Text.SECTION if compact else theme.Text.HERO,
                            weight=ft.FontWeight.W_700,
                            color=theme.Palette.WHITE,
                        ),
                        ft.Text(
                            "Entorno de visualización para señales ECG." if compact else "Entorno de visualización para adquisición y gestión de señales ECG.",
                            style=theme.Text.CAPTION if compact else theme.Text.SMALL,
                            color=theme.Palette.LOGIN_MUTED,
                        ),
                    ],
                ),
                ft.Row(
                    spacing=theme.Space.S,
                    controls=[
                        ft.Icon(ft.Icons.MONITOR_HEART, size=17, color=theme.Palette.CYAN),
                        ft.Text("PROYEK_IBM · PROTOTIPO VISUAL", style=theme.Text.MICRO, color=theme.Palette.SIDEBAR_MUTED),
                    ],
                ),
            ],
        ),
    )


def _login_form(page, compact, username, password, message, set_username, set_password, set_message, sign_in):
    return card(
        ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=theme.Space.M,
            controls=[
                ft.Column(
                    tight=True,
                    spacing=theme.Space.XS,
                    controls=[
                        ft.Text("Bienvenido", style=theme.Text.HERO, weight=ft.FontWeight.W_700, color=ft.Colors.ON_SURFACE),
                        ft.Text("Ingresa a tu espacio de trabajo", style=theme.Text.SMALL, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                ),
                ft.Container(height=theme.Space.S),
                ft.TextField(
                    key="login-username",
                    label="Usuario",
                    value=username,
                    prefix_icon=ft.Icons.PERSON,
                    on_change=lambda e: set_username(e.control.value),
                    on_submit=lambda e: sign_in(),
                ),
                ft.TextField(
                    key="login-password",
                    label="Contraseña",
                    value=password,
                    password=True,
                    can_reveal_password=True,
                    prefix_icon=ft.Icons.LOCK,
                    on_change=lambda e: set_password(e.control.value),
                    on_submit=lambda e: sign_in(),
                ),
                ft.Container(
                    height=30,
                    alignment=ft.Alignment.CENTER_LEFT,
                    content=ft.Text(message, style=theme.Text.CAPTION, color=ft.Colors.ERROR),
                ),
                ft.FilledButton(
                    content=ft.Text("Iniciar sesión", weight=ft.FontWeight.W_600),
                    icon=ft.Icons.LOGIN,
                    on_click=sign_in,
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.TextButton(content=ft.Text("Crear cuenta"), on_click=lambda: page.navigate(routes.REGISTER)),
                        ft.TextButton(
                            content=ft.Text("Recuperar contraseña"),
                            on_click=lambda: set_message("La recuperación estará disponible en la versión conectada."),
                        ),
                    ],
                ),
                ft.Divider(color=ft.Colors.OUTLINE),
                ft.Text("Acceso de demostración", style=theme.Text.CAPTION, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text("admin / admin123   ·   usuario / usuario123", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
        ),
        padding=theme.Space.XXL,
        width=450 if not compact else None,
    )


@ft.component
def LoginScreen():
    page = ft.context.page
    state: AppState = ft.use_context(StateContext)
    compact = ft.use_context(CompactContext)
    username, set_username = ft.use_state("")
    password, set_password = ft.use_state("")
    message, set_message = ft.use_state("")

    def sign_in():
        if not username.strip() or not password:
            set_message("Completa tu usuario y contraseña para continuar.")
            return
        if not state.sign_in(username, password):
            set_message("Usuario o contraseña incorrectos.")
            return
        target = routes.ADMIN_DASHBOARD if state.current_user["role"] == settings.ROLE_ADMIN else routes.USER_DASHBOARD
        page.navigate(target)

    brand = _brand_panel(compact)
    form = _login_form(page, compact, username, password, message, set_username, set_password, set_message, sign_in)
    content = (
        ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[brand, form])
        if compact
        else ft.Row(
            expand=True,
            spacing=theme.Space.L,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Container(width=410, content=brand),
                ft.Column(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[form],
                ),
            ],
        )
    )
    return Screen("Acceso", content)
