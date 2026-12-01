"""Serial sensor connection page."""

import flet as ft

import theme
from components.screen import Screen
from config import routes
from state import AppState, StateContext
from ui.components.widgets import card, section_heading, status_pill
from ui.sensor_connection import indicator_color, indicator_label


@ft.component
def SensorConnectionScreen():
    state: AppState = ft.use_context(StateContext)
    ft.use_effect(state.refresh_serial_ports, [])

    async def refresh():
        await state.refresh_serial_ports()

    async def connect():
        await state.connect_sensor()

    async def disconnect():
        await state.stop_acquisition()

    def choose_port(event):
        state.select_serial_port(event.control.value)

    ports_card = card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Puerto serial", "Conecta el Arduino que recibe el módulo AD8232"),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            ft.Dropdown(
                label="Puerto COM / dispositivo",
                value=state.selected_port or None,
                options=[ft.DropdownOption(text=port) for port in state.available_ports],
                on_select=choose_port,
                width=360,
                disabled=state.port_status == "connected" or not state.available_ports,
                hint_text="Sin puertos detectados",
            ),
            ft.OutlinedButton(
                content=ft.Text("Actualizar puertos"),
                icon=ft.Icons.REFRESH,
                on_click=refresh,
            ),
        ]),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            ft.FilledButton(
                content=ft.Text("Conectar"),
                icon=ft.Icons.USB,
                on_click=connect,
                disabled=state.port_status == "connected" or not state.selected_port,
            ),
            ft.OutlinedButton(
                content=ft.Text("Desconectar"),
                icon=ft.Icons.LINK_OFF,
                on_click=disconnect,
                disabled=state.port_status != "connected",
            ),
        ]),
        ft.Text(
            state.serial_message or "Protocolo configurado a 115200 baudios; muestreo objetivo 250 Hz.",
            style=theme.Text.CAPTION,
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
    ]))

    status_card = card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Estado del sistema", "Indicadores de enlace, sensor y adquisición"),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            status_pill(f"PUERTO · {indicator_label(state.port_status)}", indicator_color(state.port_status), icon=ft.Icons.USB),
            status_pill(f"SENSOR · {indicator_label(state.sensor_status)}", indicator_color(state.sensor_status), icon=ft.Icons.SENSOR_OCCUPIED),
            status_pill(f"ADQUISICIÓN · {indicator_label(state.acquisition_status)}", indicator_color(state.acquisition_status), icon=ft.Icons.MONITOR_HEART),
        ]),
        ft.Row(wrap=True, spacing=theme.Space.XL, controls=[
            ft.Text(f"Puerto activo: {state.selected_port or '—'}", style=theme.Text.CAPTION),
            ft.Text(f"Frecuencia: {state.sample_rate} Hz", style=theme.Text.CAPTION),
            ft.Text(f"Muestras: {state.samples_received}", style=theme.Text.CAPTION),
        ]),
    ]))

    demo_card = card(ft.Row(wrap=True, spacing=theme.Space.L, controls=[
        ft.Icon(ft.Icons.INFO_OUTLINE, color=theme.Palette.BLUE, size=24),
        ft.Column(expand=True, tight=True, spacing=theme.Space.XS, controls=[
            ft.Text("Flet Studio · acceso físico no disponible", style=theme.Text.BODY, weight=ft.FontWeight.W_600),
            ft.Text(
                "La vista previa se ejecuta en el navegador y no puede enumerar puertos COM. "
                "Prueba el monitor con MODO DEMOSTRACIÓN; el puerto serial se habilita al ejecutar "
                "la aplicación en escritorio con PySerial.",
                style=theme.Text.CAPTION,
                color=ft.Colors.ON_SURFACE_VARIANT,
            ),
        ]),
    ]))

    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        section_heading("Conexión del sensor", "Arduino → AD8232 → Serial → Monitor ECG"),
        ports_card,
        status_card,
        demo_card,
    ])
    return Screen("Conexión sensor", body, active_path=routes.SENSOR_CONNECTION)
