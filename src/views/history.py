"""ECG history table and filter controls; no records are persisted."""

import flet as ft

import theme
from components.screen import Screen
from config import routes
from ui.components.widgets import card, empty_state, section_heading


@ft.component
def HistoryScreen():
    patient_filter, set_patient_filter = ft.use_state("")
    date_filter, set_date_filter = ft.use_state("")
    owner_filter, set_owner_filter = ft.use_state("")
    message, set_message = ft.use_state("")
    table = ft.DataTable(
        columns=[ft.DataColumn(ft.Text(label)) for label in ("Registro", "Paciente", "Fecha", "Responsable", "Duración", "Estado")],
        rows=[],
        column_spacing=26,
    )
    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Filtros", "Acota la búsqueda de sesiones"),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                ft.TextField(label="Paciente", prefix_icon=ft.Icons.SEARCH, width=220, value=patient_filter, on_change=lambda e: set_patient_filter(e.control.value)),
                ft.TextField(label="Fecha", prefix_icon=ft.Icons.CALENDAR_MONTH, width=180, value=date_filter, on_change=lambda e: set_date_filter(e.control.value)),
                ft.TextField(label="Responsable", width=220, value=owner_filter, on_change=lambda e: set_owner_filter(e.control.value)),
                ft.FilledButton(content=ft.Text("Buscar"), icon=ft.Icons.SEARCH, on_click=lambda: set_message("No hay registros de ECG en memoria.")),
            ]),
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                section_heading("Historial de ECG", "Sesiones registradas en el sistema"),
                ft.Row(tight=True, controls=[
                    ft.OutlinedButton(content=ft.Text("Visualizar"), icon=ft.Icons.PREVIEW, on_click=lambda: set_message("Selecciona una sesión para visualizar.")),
                    ft.OutlinedButton(content=ft.Text("Exportar"), icon=ft.Icons.FILE_DOWNLOAD, on_click=lambda: set_message("La exportación se habilitará en una fase posterior.")),
                    ft.IconButton(icon=ft.Icons.DELETE, tooltip="Eliminar", on_click=lambda: set_message("No hay una sesión seleccionada.")),
                ]),
            ]),
            ft.Row(scroll=ft.ScrollMode.AUTO, controls=[table]),
            empty_state("Sin sesiones registradas", "Los ECG adquiridos aparecerán aquí cuando se integre el módulo de adquisición.", ft.Icons.HISTORY),
            ft.Text(message, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
    ])
    return Screen("Historial", body, active_path=routes.HISTORY)
