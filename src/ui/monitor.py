"""Live acquisition, processing metrics, and ECG plots with R-peak markers."""

from collections.abc import Callable

import flet as ft
import flet_charts as fch

import theme
from services.acquisition_service import VISIBLE_SAMPLES
from ui.components.widgets import card, metric_card, section_heading, status_pill
from ui.sensor_connection import indicator_color, indicator_label


def _line_series(points, color: str, width: float = 2) -> fch.LineChartData:
    return fch.LineChartData(
        points=points, color=color, stroke_width=width,
        rounded_stroke_join=True, point=False,
    )


def signal_chart(
    samples: tuple[float, ...] | tuple[int, ...],
    sample_count: int,
    *,
    r_peak_indices: tuple[int, ...] = (),
    processed_values: tuple[float, ...] = (),
    processed_indices: tuple[int, ...] = (),
    window_samples: int = 2500,
    filtered: bool = False,
    height: int = 290,
) -> ft.Control:
    """Draw source-aligned raw/filtered values and R markers over a sample window."""
    visible = list(samples[-window_samples:])
    visible_count = min(window_samples, sample_count)
    padding = max(0, window_samples - visible_count)
    first_index = max(0, sample_count - window_samples)
    series: list[fch.LineChartData] = []
    if filtered:
        aligned = [
            (index - first_index + padding, value)
            for index, value in zip(processed_indices, processed_values)
            if first_index <= index < first_index + visible_count
        ]
        segment: list[tuple[int, float]] = []
        previous_x: int | None = None
        for item in aligned:
            if previous_x is not None and item[0] != previous_x + 1:
                if len(segment) >= 2:
                    series.append(_line_series([fch.LineChartDataPoint(x=x, y=y) for x, y in segment], theme.Palette.CYAN))
                segment = []
            segment.append(item)
            previous_x = item[0]
        if len(segment) >= 2:
            series.append(_line_series([fch.LineChartDataPoint(x=x, y=y) for x, y in segment], theme.Palette.CYAN))
        y_min, y_max = -300, 300
    else:
        points = [fch.LineChartDataPoint(x=padding + index, y=value) for index, value in enumerate(visible)]
        if points:
            series.append(_line_series(points, theme.Palette.CYAN))
        y_min, y_max = 0, 1023

    for r_index in r_peak_indices:
        x = r_index - first_index + padding
        if 0 <= x < window_samples:
            # A two-point series at a shared x draws the detected R location as a vertical marker.
            series.append(_line_series([
                fch.LineChartDataPoint(x=x, y=y_min),
                fch.LineChartDataPoint(x=x, y=y_max),
            ], theme.Palette.YELLOW, 1))
    return fch.LineChart(
        data_series=series,
        min_x=0, max_x=max(1, window_samples - 1), min_y=y_min, max_y=y_max,
        bgcolor=theme.Palette.MONITOR_BG,
        horizontal_grid_lines=fch.ChartGridLines(interval=(y_max - y_min) / 8, color=theme.Palette.MONITOR_GRID_MAJOR, width=1),
        vertical_grid_lines=fch.ChartGridLines(interval=max(1, window_samples // 10), color=theme.Palette.MONITOR_GRID, width=1),
        left_axis=fch.ChartAxis(show_labels=False, show_min=False, show_max=False),
        bottom_axis=fch.ChartAxis(show_labels=False, show_min=False, show_max=False),
        interactive=False,
        height=height,
    )


def acquisition_card(state) -> ft.Control:
    origin_color = theme.Palette.YELLOW if state.is_demo else theme.Palette.TEAL
    note = (
        "MODO DEMOSTRACIÓN: señal sintética; no es una medición fisiológica."
        if state.is_demo else
        "Puerto serial seleccionado; el funcionamiento físico del AD8232 no se confirma sin prueba física."
        if state.port_status == "connected" else "Sin señal física activa."
    )
    return card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Adquisición", "Muestreo objetivo 250 Hz · actualización visual por lotes (25 Hz)"),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            status_pill(f"PUERTO COM · {indicator_label(state.port_status)}", indicator_color(state.port_status), icon=ft.Icons.USB),
            status_pill(f"SENSOR · {indicator_label(state.sensor_status)}", _state_color(state.sensor_status), icon=ft.Icons.SENSOR_OCCUPIED),
            status_pill(f"ADQUISICIÓN · {indicator_label(state.acquisition_status)}", _state_color(state.acquisition_status), icon=ft.Icons.MONITOR_HEART),
            status_pill(f"ORIGEN · {state.source_label}", origin_color, icon=ft.Icons.INFO_OUTLINE),
        ]),
        ft.Row(wrap=True, spacing=theme.Space.XL, controls=[
            ft.Text(f"COM: {state.selected_port or '—'}", style=theme.Text.CAPTION),
            ft.Text(f"Muestreo: {state.sample_rate} Hz", style=theme.Text.CAPTION),
            ft.Text(f"Muestras: {state.samples_received} · retenidas: {state.raw_sample_count}", style=theme.Text.CAPTION),
            ft.Text(f"Duración: {state.acquisition_seconds:.1f} s", style=theme.Text.CAPTION),
            ft.Text(f"Tramas inválidas: {state.malformed_frames}", style=theme.Text.CAPTION),
            ft.Text(f"Saltos de secuencia: {state.sequence_gaps}", style=theme.Text.CAPTION),
        ]),
        ft.Text(note, style=theme.Text.CAPTION, color=origin_color),
    ]))


def trace_card(state) -> ft.Control:
    window_samples = state.analysis_window_samples
    window_seconds = state.analysis_window_seconds
    marker_indices = state.r_peak_indices
    graph_cards = []
    for title, filtered in (("ECG original · ADC sin modificar", False), ("ECG procesado · banda 5–15 Hz", True)):
        chart = signal_chart(
            state.raw_analysis_signal if not filtered else state.processed_ecg_signal,
            state.raw_sample_count,
            r_peak_indices=marker_indices,
            processed_values=state.processed_ecg_signal,
            processed_indices=state.processed_sample_indices,
            window_samples=window_samples,
            filtered=filtered,
            height=280,
        )
        graph_cards.append(ft.Container(expand=True, min_width=320, content=ft.Column(spacing=theme.Space.S, controls=[
            ft.Text(title, style=theme.Text.MICRO, weight=ft.FontWeight.W_600, color=theme.Palette.MONITOR_TEXT),
            chart,
        ])))
    plot = ft.Container(
        padding=theme.Space.M, border_radius=theme.Radius.L, bgcolor=theme.Palette.MONITOR_BG,
        content=ft.Column(spacing=theme.Space.S, controls=[
            ft.Row(wrap=True, spacing=theme.Space.L, controls=[
                ft.Text(f"{window_samples} muestras · {window_seconds} s · Fs={state.sample_rate} Hz", style=theme.Text.MICRO, color=theme.Palette.GRAPH_MUTED),
                ft.Text("Marcas amarillas = onda R localizada", style=theme.Text.MICRO, color=theme.Palette.YELLOW),
            ]),
            ft.Row(wrap=True, spacing=theme.Space.M, run_spacing=theme.Space.M, controls=graph_cards),
        ]),
    )
    return card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Monitor ECG", "La interfaz consume lotes del servicio sin bloquear la adquisición"),
        plot,
        ft.Text("La captura ADC original y sus timestamps se conservan intactos. El filtrado 5–15 Hz se usa sólo para análisis; no reemplaza ni modifica la señal guardada. Los resultados son experimentales, no diagnósticos.", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
    ]))


def analysis_card(state) -> ft.Control:
    bpm_value = f"{state.bpm_instant:.1f}" if state.bpm_instant is not None else "—"
    avg_value = f"{state.bpm_average:.1f}" if state.bpm_average is not None else "—"
    rr_value = f"{state.rr_latest_ms:.0f} ms" if state.rr_latest_ms is not None else "—"
    details = ft.Row(wrap=True, spacing=theme.Space.XL, controls=[
        ft.Text(f"QRS detectados: {state.qrs_count}", style=theme.Text.CAPTION),
        ft.Text(f"RR promedio: {state.rr_average_ms:.0f} ms" if state.rr_average_ms is not None else "RR promedio: —", style=theme.Text.CAPTION),
        ft.Text(f"Variabilidad RR (DE): {state.rr_std_ms:.1f} ms" if state.rr_std_ms is not None else "Variabilidad RR (DE): —", style=theme.Text.CAPTION),
        ft.Text(f"Tiempo desde último QRS: {state.seconds_since_qrs:.2f} s" if state.seconds_since_qrs is not None else "Tiempo desde último QRS: —", style=theme.Text.CAPTION),
        ft.Text(f"Retardo nominal: {state.detector_latency_ms:.0f} ms", style=theme.Text.CAPTION),
        ft.Text(f"RR válidos: {state.valid_rr_count} · atípicos descartados: {state.rejected_rr_count}", style=theme.Text.CAPTION),
    ])
    warnings = [ft.Text(item, style=theme.Text.CAPTION, color=ft.Colors.ERROR) for item in state.quality_warnings]
    return card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Frecuencia cardiaca y calidad", "RR = diferencia de índices R / 250 Hz; BPM promedio = media de los BPM por RR válido"),
        ft.Row(wrap=True, spacing=theme.Space.M, run_spacing=theme.Space.M, controls=[
            metric_card("BPM instantáneo", bpm_value, ft.Icons.MONITOR_HEART, theme.Palette.TEAL, "60 / último RR válido"),
            metric_card("BPM promedio", avg_value, ft.Icons.SHOW_CHART, theme.Palette.BLUE, "media móvil de hasta 8 BPM por intervalo"),
            metric_card("Último RR", rr_value, ft.Icons.TIMELINE, theme.Palette.YELLOW, "latidos consecutivos válidos"),
        ]),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            status_pill(f"DETECTOR · {state.detector_status}", theme.Palette.TEAL if state.detector_initialized else theme.Palette.YELLOW),
            status_pill(f"CALIDAD · {state.signal_quality}", _quality_color(state.signal_quality)),
            status_pill(f"ELECTRODOS · {indicator_label(state.sensor_status)}", _state_color(state.sensor_status)),
        ]),
        details,
        *warnings,
        ft.Text("Indicadores académicos/experimentales; no constituyen diagnóstico ni validación clínica.", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
    ]))


def source_card(state, choose_port: Callable, refresh: Callable, connect: Callable) -> ft.Control:
    return card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Fuente física", "La conexión serial no verifica por sí sola el funcionamiento del sensor"),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            ft.Dropdown(label="Puerto COM", value=state.selected_port or None,
                        options=[ft.DropdownOption(text=port) for port in state.available_ports],
                        on_select=choose_port, width=220,
                        disabled=state.port_status == "connected" or not state.available_ports,
                        hint_text="Sin puertos detectados"),
            ft.OutlinedButton(content=ft.Text("Actualizar COM"), icon=ft.Icons.REFRESH, on_click=refresh),
            ft.OutlinedButton(content=ft.Text("Conectar AD8232"), icon=ft.Icons.USB, on_click=connect,
                              disabled=state.port_status == "connected" or not state.selected_port),
        ]),
        ft.Text(state.serial_message or "Selecciona un puerto para captura física o usa la demo rotulada.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
    ]))


def controls_card(state, run: Callable, pause: Callable, resume: Callable, stop: Callable, demo: Callable) -> ft.Control:
    return card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Controles", "RUN usa el puerto seleccionado; la simulación es independiente"),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            ft.FilledButton(content=ft.Text("RUN"), icon=ft.Icons.PLAY_ARROW, on_click=run,
                            disabled=state.acquisition_status in ("running", "waiting")),
            ft.OutlinedButton(content=ft.Text("PAUSE"), icon=ft.Icons.PAUSE, on_click=pause,
                              disabled=state.acquisition_status not in ("running", "waiting")),
            ft.OutlinedButton(content=ft.Text("RESUME"), icon=ft.Icons.PLAY_ARROW, on_click=resume,
                              disabled=state.acquisition_status != "paused"),
            ft.OutlinedButton(content=ft.Text("STOP"), icon=ft.Icons.STOP, on_click=stop,
                              disabled=state.acquisition_status == "stopped"),
            ft.FilledButton(content=ft.Text("INICIAR DEMO"), icon=ft.Icons.SHOW_CHART, on_click=demo),
        ]),
    ]))


def _quality_color(value: str) -> str:
    if value == "CALIDAD ACEPTABLE":
        return theme.Palette.GREEN
    if value in ("PROCESANDO", "SEÑAL INESTABLE"):
        return theme.Palette.YELLOW
    return ft.Colors.ERROR


def _state_color(value: str) -> str:
    if value in ("connected", "running"):
        return theme.Palette.GREEN
    if value in ("waiting", "paused", "simulated", "available", "lead_off"):
        return theme.Palette.YELLOW
    return ft.Colors.ERROR
