"""User landing dashboard with sample status indicators and empty clinical data."""

import flet as ft

import theme
from components.screen import Screen
from config import routes
from state import AppState, StateContext
from ui.components.widgets import card, metric_card, section_heading, status_pill


@ft.component
def UserDashboardScreen():
    state: AppState = ft.use_context(StateContext)
    user = state.current_user or {"name": "Usuario"}
    ft.use_effect(state.load_current_user_patients, [user.get("id")])
    latest_patient = state.patients[0] if state.patients else None
    latest_patient_name = (
        f"{latest_patient['nombre']} {latest_patient['apellido_paterno']}" if latest_patient else "—"
    )
    metrics = ft.Row(
        wrap=True,
        spacing=theme.Space.M,
        run_spacing=theme.Space.M,
        controls=[
            metric_card("Estado MQTT", "Desconectado", ft.Icons.CLOUD_OFF, theme.Palette.YELLOW),
            metric_card("Estado sensor", state.sensor_status.upper(), ft.Icons.SENSORS, theme.Palette.BLUE),
            metric_card("Puerto COM", state.selected_port or "—", ft.Icons.SETTINGS_INPUT_ANTENNA, theme.Palette.TEAL),
            metric_card("Total pacientes", str(len(state.patients)), ft.Icons.GROUPS, theme.Palette.GREEN),
            metric_card("Último paciente", latest_patient_name, ft.Icons.PERSON, theme.Palette.TEAL, latest_patient["identificador_paciente"] if latest_patient else "Sin registros"),
            metric_card("ECG en sesión", str(state.raw_sample_count), ft.Icons.MONITOR_HEART, theme.Palette.CYAN, state.source_label),
            metric_card("Última sesión", "—", ft.Icons.HISTORY, theme.Palette.SLATE),
        ],
    )
    content = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=theme.Space.L,
        controls=[
            card(
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Column(tight=True, spacing=theme.Space.S, controls=[
                            ft.Text(f"Bienvenido, {user['name']}", style=theme.Text.HERO, weight=ft.FontWeight.W_700, color=ft.Colors.ON_SURFACE),
                            ft.Text("Tu espacio de monitoreo biomédico está listo para configurar.", style=theme.Text.SMALL, color=ft.Colors.ON_SURFACE_VARIANT),
                        ]),
                        status_pill("ENTORNO DE DEMOSTRACIÓN", theme.Palette.TEAL),
                    ],
                ),
            ),
            section_heading("Resumen del sistema", "Indicadores visuales · sin conexiones activas"),
            metrics,
            card(
                ft.Column(spacing=theme.Space.M, controls=[
                    section_heading("Actividad reciente", "La última sesión se mantiene en memoria; el historial persistente queda pendiente."),
                    ft.Container(height=1, bgcolor=ft.Colors.OUTLINE),
                    ft.Row(spacing=theme.Space.M, controls=[
                        ft.Icon(ft.Icons.INFO, color=theme.Palette.TEAL),
                        ft.Text(f"{state.acquisition_status.upper()} · {state.source_label} · {state.raw_sample_count} muestras originales en memoria.", color=ft.Colors.ON_SURFACE_VARIANT, style=theme.Text.SMALL),
                    ]),
                ]),
            ),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                ft.FilledButton(content=ft.Text("Abrir monitor ECG"), icon=ft.Icons.MONITOR_HEART, on_click=lambda: ft.context.page.navigate(routes.MONITOR)),
                ft.OutlinedButton(content=ft.Text("Ver pacientes"), icon=ft.Icons.GROUPS, on_click=lambda: ft.context.page.navigate(routes.PATIENTS)),
            ]),
        ],
    )
    return Screen("Dashboard Usuario", content, active_path=routes.USER_DASHBOARD)
