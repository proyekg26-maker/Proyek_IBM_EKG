"""Responsive shell shared by public and authenticated routes."""

import flet as ft

import theme
from config import routes, settings
from state import AppState, StateContext

CompactContext = ft.create_context(False)
_USER_MENU = [
    (routes.USER_DASHBOARD, "Dashboard", ft.Icons.DASHBOARD),
    (routes.PATIENTS, "Pacientes", ft.Icons.GROUPS),
    (routes.SENSOR_CONNECTION, "Conexión sensor", ft.Icons.USB),
    (routes.MONITOR, "Monitor ECG", ft.Icons.MONITOR_HEART),
    (routes.ADVANCED, "ECG avanzado", ft.Icons.ANALYTICS),
    (routes.HISTORY, "Historial", ft.Icons.HISTORY),
    (routes.SETTINGS, "Configuración", ft.Icons.SETTINGS),
]
_ADMIN_MENU = [
    (routes.ADMIN_DASHBOARD, "Administración", ft.Icons.ADMIN_PANEL_SETTINGS),
    (routes.ADMIN_MONITORING, "Monitoreo multiusuario", ft.Icons.MONITOR_HEART),
    (routes.PATIENTS, "Pacientes", ft.Icons.GROUPS),
    (routes.SENSOR_CONNECTION, "Conexión sensor", ft.Icons.USB),
    (routes.MONITOR, "Monitor ECG", ft.Icons.MONITOR_HEART),
    (routes.ADVANCED, "ECG avanzado", ft.Icons.ANALYTICS),
    (routes.HISTORY, "Historial", ft.Icons.HISTORY),
    (routes.MQTT, "Configuración MQTT", ft.Icons.CLOUD),
    (routes.SETTINGS, "Configuración general", ft.Icons.SETTINGS),
]


def _menu_item(page, path, label, icon, active, collapsed):
    return ft.Container(
        tooltip=label if collapsed else None,
        padding=ft.Padding.symmetric(horizontal=theme.Space.M, vertical=theme.Space.M),
        border_radius=theme.Radius.M,
        bgcolor=theme.Palette.SLATE if active else None,
        animate=ft.Animation(duration=180, curve=ft.AnimationCurve.EASE_OUT),
        ink=True,
        on_click=lambda e, destination=path: page.navigate(destination),
        content=ft.Row(
            tight=collapsed,
            spacing=theme.Space.M,
            alignment=ft.MainAxisAlignment.CENTER if collapsed else ft.MainAxisAlignment.START,
            controls=[
                ft.Icon(icon, size=19, color=theme.Palette.CYAN if active else theme.Palette.MUTED_ON_DARK),
                *([] if collapsed else [ft.Text(label, style=theme.Text.CAPTION, color=theme.Palette.WHITE)]),
            ],
        ),
    )


def _sidebar(page, state, user, active_path, collapsed):
    menu = _ADMIN_MENU if user["role"] == settings.ROLE_ADMIN else _USER_MENU
    menu_controls = [
        _menu_item(page, path, label, icon, path == active_path, collapsed)
        for path, label, icon in menu
    ]
    profile_controls = []
    if not collapsed:
        profile_controls.append(ft.Column(
            expand=True,
            tight=True,
            controls=[
                ft.Text(user["name"], style=theme.Text.MICRO, color=theme.Palette.WHITE, max_lines=1),
                ft.Text(user["role"], style=theme.Text.MICRO, color=theme.Palette.SIDEBAR_MUTED),
            ],
        ))
    profile_controls.append(ft.IconButton(
        icon=ft.Icons.LOGOUT,
        icon_color=theme.Palette.MUTED_ON_DARK,
        icon_size=18,
        tooltip="Cerrar sesión",
        on_click=lambda: _sign_out(page, state),
    ))
    return ft.Container(
        width=76 if collapsed else 248,
        bgcolor=theme.Palette.NAVY,
        padding=theme.Space.M,
        animate=ft.Animation(duration=200, curve=ft.AnimationCurve.EASE_OUT),
        content=ft.Column(
            expand=True,
            spacing=theme.Space.S,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Container(
                    padding=ft.Padding.symmetric(vertical=theme.Space.M),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Image(src="uaa_logo.png", width=46 if collapsed else 188, height=54, fit=ft.BoxFit.CONTAIN),
                ),
                ft.Divider(color=theme.Palette.SIDEBAR_DIVIDER, thickness=1),
                *menu_controls,
                ft.Container(expand=True),
                ft.Divider(color=theme.Palette.SIDEBAR_DIVIDER, thickness=1),
                ft.Container(
                    tooltip=f"{user['name']} · {user['role']}" if collapsed else None,
                    padding=theme.Space.S,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER if collapsed else ft.MainAxisAlignment.START,
                        spacing=theme.Space.S,
                        controls=[
                            ft.Icon(ft.Icons.PERSON, color=theme.Palette.CYAN, size=22),
                            *profile_controls,
                        ],
                    ),
                ),
            ],
        ),
    )


def _sign_out(page, state: AppState):
    state.sign_out()
    page.navigate(routes.LOGIN)


def _authenticated_content(page, state, user, title, body, active_path, collapsed, set_collapsed):
    header = ft.Container(
        bgcolor=ft.Colors.SURFACE,
        padding=ft.Padding.symmetric(horizontal=theme.Space.L, vertical=theme.Space.S),
        border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE)),
        content=ft.Row(controls=[
            ft.IconButton(icon=ft.Icons.MENU, tooltip="Contraer/expandir menú", on_click=lambda: set_collapsed(not collapsed)),
            ft.Column(
                expand=True,
                tight=True,
                spacing=theme.Space.XS,
                controls=[
                    ft.Text(title, style=theme.Text.SECTION, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE),
                    ft.Text("Instrumentación biomédica · PROYEK_IBM", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
            ),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=theme.Space.M, vertical=theme.Space.S),
                border_radius=theme.Radius.L,
                bgcolor=ft.Colors.with_opacity(0.1, theme.Palette.GREEN),
                content=ft.Row(tight=True, spacing=theme.Space.S, controls=[
                    ft.Container(width=7, height=7, border_radius=theme.Radius.PILL, bgcolor=theme.Palette.GREEN),
                    ft.Text("Modo demo", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE),
                ]),
            ),
        ]),
    )
    return ft.Row(
        expand=True,
        spacing=0,
        controls=[
            _sidebar(page, state, user, active_path, collapsed),
            ft.VerticalDivider(width=1, thickness=1, color=ft.Colors.OUTLINE),
            ft.Column(expand=True, spacing=0, controls=[
                header,
                ft.Container(expand=True, padding=theme.Space.L, content=body),
            ]),
        ],
    )


@ft.component
def Screen(title: str, body: ft.Control, *, active_path: str | None = None, required_role: str | None = None):
    page = ft.context.page
    compact = ft.use_context(CompactContext)
    state: AppState = ft.use_context(StateContext)
    collapsed, set_collapsed = ft.use_state(compact)
    ft.use_effect(lambda: set_collapsed(True) if compact else None, [compact])
    user = state.current_user

    if active_path is not None and (user is None or (required_role and user["role"] != required_role)):
        active_path = None
        body = ft.Column(
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=theme.Space.M,
            controls=[
                ft.Icon(ft.Icons.LOCK, size=42, color=theme.Palette.TEAL),
                ft.Text("Acceso restringido", style=theme.Text.HEADING, weight=ft.FontWeight.W_600),
                ft.Text("Inicia sesión con un perfil autorizado para continuar.", color=ft.Colors.ON_SURFACE_VARIANT),
                ft.FilledButton(content=ft.Text("Ir al inicio de sesión"), on_click=lambda: page.navigate(routes.LOGIN)),
            ],
        )

    if active_path is None:
        content = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            padding=theme.Space.L,
            content=ft.Container(max_width=theme.MAX_CONTENT_WIDTH, expand=True, content=body),
        )
    else:
        content = _authenticated_content(page, state, user, title, body, active_path, collapsed, set_collapsed)

    return ft.View(
        route=ft.use_view_path(),
        padding=0,
        spacing=0,
        bgcolor=ft.Colors.SURFACE,
        controls=[ft.SafeArea(expand=True, content=content)],
    )
