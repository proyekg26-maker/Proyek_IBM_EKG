"""General visual preferences and system toggles."""

import flet as ft

import theme
from components.screen import Screen
from config import routes
from state import AppState, StateContext
from ui.components.widgets import card, section_heading


@ft.component
def GeneralSettingsScreen():
    state: AppState = ft.use_context(StateContext)
    auto_save, set_auto_save = ft.use_state(False)
    show_tooltips, set_show_tooltips = ft.use_state(True)

    def theme_option(label: str, dark: bool, icon: str):
        selected = state.dark_mode == dark
        return ft.Container(
            width=190,
            padding=theme.Space.L,
            border_radius=theme.Radius.M,
            border=ft.Border.all(1, theme.Palette.TEAL if selected else ft.Colors.OUTLINE),
            bgcolor=ft.Colors.with_opacity(0.1, theme.Palette.TEAL) if selected else ft.Colors.SURFACE,
            ink=True,
            on_click=lambda: state.set_theme(dark),
            content=ft.Row(spacing=theme.Space.M, controls=[
                ft.Icon(icon, color=theme.Palette.TEAL if selected else ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(label, weight=ft.FontWeight.W_600 if selected else ft.FontWeight.NORMAL),
            ]),
        )

    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        card(ft.Column(spacing=theme.Space.L, controls=[
            section_heading("Apariencia", "Elige el modo visual de la aplicación"),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                theme_option("Claro", False, ft.Icons.LIGHT_MODE),
                theme_option("Oscuro", True, ft.Icons.DARK_MODE),
            ]),
            ft.Text(f"Tema actual: {'Oscuro' if state.dark_mode else 'Claro'}", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Comportamiento", "Preferencias locales de la interfaz"),
            ft.Switch(label="Guardar preferencias automáticamente", value=auto_save, on_change=lambda e: set_auto_save(e.control.value)),
            ft.Switch(label="Mostrar ayudas contextuales", value=show_tooltips, on_change=lambda e: set_show_tooltips(e.control.value)),
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Información del sistema"),
            ft.Row(wrap=True, spacing=theme.Space.XXL, controls=[
                ft.Column(tight=True, controls=[ft.Text("Versión", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT), ft.Text("0.1.0 · Prototipo visual")]),
                ft.Column(tight=True, controls=[ft.Text("Perfil", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT), ft.Text("Científico biomédico")]),
                ft.Column(tight=True, controls=[ft.Text("Persistencia", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT), ft.Text("Local · SharedPreferences")]),
            ]),
        ])),
        ft.Text("Los cambios de apariencia duran solo durante esta sesión.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
    ])
    return Screen("Configuración General", body, active_path=routes.SETTINGS)
