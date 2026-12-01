"""Live ECG monitor screen with explicit physical and simulated sources."""

import flet as ft
import theme
from components.screen import Screen
from config import routes
from state import AppState, StateContext
from ui.monitor import acquisition_card, analysis_card, controls_card, source_card, trace_card


@ft.component
def MonitorScreen():
    state: AppState = ft.use_context(StateContext)
    ft.use_effect(state.refresh_serial_ports, [])

    async def run():
        if state.acquisition_status == "paused":
            state.resume_acquisition()
        elif state.acquisition_status in ("running", "waiting") and state.port_status == "connected":
            return
        elif state.selected_port:
            await state.connect_sensor()
        else:
            state.serial_message = "Selecciona y conecta un puerto, o usa INICIAR DEMO."

    async def run_demo():
        await state.start_demo()

    def pause():
        state.pause_acquisition()

    def resume():
        state.resume_acquisition()

    async def stop():
        await state.stop_acquisition()

    async def refresh_ports():
        await state.refresh_serial_ports()

    async def connect_selected_port():
        await state.connect_sensor()

    def choose_port(event):
        state.select_serial_port(event.control.value)

    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        acquisition_card(state),
        analysis_card(state),
        trace_card(state),
        source_card(state, choose_port, refresh_ports, connect_selected_port),
        controls_card(state, run, pause, resume, stop, run_demo),
    ])
    return Screen("Monitor ECG", body, active_path=routes.MONITOR)
