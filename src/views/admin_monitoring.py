"""Isolated per-user/per-device administrator monitor; current feeds are DEMO only."""

import flet as ft

import theme
from components.screen import Screen
from config import routes, settings
from state import AppState, StateContext
from ui.components.widgets import card, section_heading, status_pill
from ui.monitor import signal_chart


@ft.component

def AdminMonitoringScreen():
    state: AppState = ft.use_context(StateContext)
    actor = state.current_user
    revision = state.admin_revision
    streams = state.multiuser_monitor.list_streams(actor) if actor else []
    options = [
        (f"{stream['user_id']} / {stream['device_id']}", stream)
        for stream in streams
    ]
    selected, set_selected = ft.use_state(options[0][0] if options else "")
    selection = next((stream for key, stream in options if key == selected), None)
    snapshot = None
    if selection and actor:
        try:
            snapshot = state.multiuser_monitor.snapshot(
                actor, selection["user_id"], selection["device_id"],
            )
        except (KeyError, PermissionError):
            snapshot = None

    def append_demo_batch():
        if not actor or actor.get("role") != settings.ROLE_ADMIN or not selection:
            return
        if not selection.get("is_demo"):
            return
        state.advance_admin_demo(selection["user_id"], selection["device_id"], batch_size=25)

    if snapshot:
        values = snapshot["samples"]
        chart = signal_chart(values, len(values), window_samples=2500, height=300)
        source_label = "MODO DEMOSTRACIÓN" if snapshot["is_demo"] else "MQTT REAL · NO VALIDADO"
        source_color = theme.Palette.YELLOW if snapshot["is_demo"] else theme.Palette.TEAL
        status_controls = [
            status_pill(f"ORIGEN · {snapshot['signal_source']}", source_color),
            status_pill(f"CONEXIÓN · {snapshot['connection_status']}", theme.Palette.YELLOW if snapshot["is_demo"] else theme.Palette.TEAL),
            status_pill(f"ADQUISICIÓN · {snapshot['acquisition_status']}", theme.Palette.BLUE),
            status_pill(f"ELECTRODOS · {'LEAD-OFF' if snapshot['lead_off'] else 'NO REPORTADO'}", theme.Palette.YELLOW),
        ]
        data_controls = [
            ft.Text(f"Usuario origen: {snapshot['user_id']} · dispositivo: {snapshot['device_id']}", style=theme.Text.CAPTION, selectable=True),
            ft.Text(f"Secuencia: {snapshot['sequence']} · mensajes: {snapshot['message_count']} · rechazados: {snapshot['rejected_count']}", style=theme.Text.CAPTION),
            ft.Text(f"Timestamp UTC: {snapshot['timestamp_utc'] or '—'} · Fs: {snapshot['sampling_rate']} Hz · buffer: {snapshot['samples_count']} muestras", style=theme.Text.CAPTION),
            ft.Text(f"BPM: NO DISPONIBLE · calidad: {snapshot['quality']} · actualización local {revision}", style=theme.Text.CAPTION),
        ]
    else:
        values = ()
        chart = ft.Container(height=theme.Space.XXL * 4, alignment=ft.Alignment.CENTER, content=ft.Text("No hay un flujo disponible para esta selección."))
        source_label = "SIN FLUJO"
        source_color = theme.Palette.SLATE
        status_controls = [status_pill("SIN FLUJO", source_color)]
        data_controls = [ft.Text("No se recibieron muestras para el usuario/dispositivo seleccionado.", style=theme.Text.CAPTION)]

    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            ft.Column(tight=True, controls=[
                ft.Text("Monitoreo multiusuario", style=theme.Text.HEADING, weight=ft.FontWeight.W_700),
                ft.Text("Cada señal se conserva en un buffer aislado por usuario y dispositivo.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
            ]),
            status_pill(source_label, source_color, icon=ft.Icons.INFO_OUTLINE),
        ]),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Seleccionar flujo", "La lista DEMO no representa una recepción del broker"),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                ft.Dropdown(label="Usuario / dispositivo", value=selected or None, width=340,
                            options=[ft.DropdownOption(key=key, text=key) for key, _ in options],
                            on_select=lambda e: set_selected(e.control.value or ""),
                            hint_text="Sin usuarios"),
                ft.FilledButton(content=ft.Text("Avanzar 25 muestras DEMO"), icon=ft.Icons.PLAY_ARROW,
                                on_click=append_demo_batch,
                                disabled=not bool(selection and selection.get("is_demo"))),
            ]),
            ft.Row(wrap=True, spacing=theme.Space.S, controls=status_controls),
            *data_controls,
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("ECG por dispositivo", "Buffer independiente; la traza se identifica con su origen"),
            chart,
            ft.Text("Las trazas visibles aquí son sintéticas y se etiquetan DEMO. No hay una suscripción global MQTT conectada ni ACL de EMQX validadas. BPM y calidad no se fabrican.", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
        ft.Row(wrap=True, controls=[
            ft.OutlinedButton(content=ft.Text("Volver a administración"), icon=ft.Icons.ARROW_BACK,
                              on_click=lambda: ft.context.page.navigate(routes.ADMIN_DASHBOARD)),
        ]),
    ])
    return Screen("Monitoreo multiusuario", body, active_path=routes.ADMIN_MONITORING, required_role=settings.ROLE_ADMIN)
