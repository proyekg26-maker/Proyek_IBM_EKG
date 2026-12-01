"""Flet Charts views for the reference Fase 9 magnitude and phase spectra."""

import math

import flet as ft
import flet_charts as fch

import theme
from ui.components.widgets import card, section_heading


def _points(frequencies: tuple[float, ...], values: tuple[float, ...]):
    return [
        fch.LineChartDataPoint(x=float(frequency), y=float(value))
        for frequency, value in zip(frequencies, values)
        if math.isfinite(float(frequency)) and math.isfinite(float(value))
    ]


def _axis_title(label: str) -> ft.Text:
    return ft.Text(label, style=theme.Text.MICRO, color=theme.Palette.GRAPH_MUTED)


def magnitude_chart(
    frequencies: tuple[float, ...],
    magnitude: tuple[float, ...],
    *,
    bpm: float | None,
    height: int = 320,
) -> ft.Control:
    """One-sided normalized magnitude, reference band overlays, and BPM marker."""
    data: list[fch.LineChartData] = []
    base_points = _points(frequencies, magnitude)
    if base_points:
        data.append(fch.LineChartData(
            points=base_points,
            color=theme.ECGSpectrum.CYAN,
            stroke_width=2.5,
            rounded_stroke_join=True,
            point=False,
            below_line_bgcolor=ft.Colors.with_opacity(0.14, theme.ECGSpectrum.CYAN),
            below_line_cutoff_y=0,
        ))
        # With Δf=1 Hz the original Respiración band (0–0.5 Hz) contains
        # only the DC bin; the remaining series follow the exact band limits.
        bands = (
            ("Respiración", lambda f: 0 <= f <= 0.5, theme.ECGSpectrum.ORANGE),
            ("Ondas P-T", lambda f: 0.5 < f <= 5, theme.ECGSpectrum.YELLOW),
            ("Complejo QRS", lambda f: 5 < f <= 15, theme.ECGSpectrum.GREEN),
            ("EMG", lambda f: 15 < f <= 40, theme.ECGSpectrum.RED),
        )
        for _label, in_band, color in bands:
            points = [
                fch.LineChartDataPoint(x=float(f), y=float(m))
                for f, m in zip(frequencies, magnitude)
                if in_band(float(f)) and math.isfinite(float(m))
            ]
            if len(points) >= 2:
                data.append(fch.LineChartData(
                    points=points, color=color, stroke_width=3.5,
                    rounded_stroke_join=True, point=False,
                ))
    if bpm is not None and bpm > 0:
        heart_hz = bpm / 60.0
        if heart_hz <= 40:
            data.append(fch.LineChartData(
                points=[fch.LineChartDataPoint(x=heart_hz, y=0),
                        fch.LineChartDataPoint(x=heart_hz, y=1.05)],
                color=ft.Colors.WHITE, stroke_width=1.5, dash_pattern=[4, 4], point=False,
            ))

    chart = fch.LineChart(
        data_series=data,
        min_x=0, max_x=40, min_y=0, max_y=1.08,
        baseline_y=0,
        bgcolor=theme.Palette.MONITOR_BG,
        horizontal_grid_lines=fch.ChartGridLines(interval=0.2, color=theme.Palette.MONITOR_GRID, width=1),
        vertical_grid_lines=fch.ChartGridLines(interval=5, color=theme.Palette.MONITOR_GRID, width=1),
        left_axis=fch.ChartAxis(title=_axis_title("Magnitud relativa"), show_labels=False, show_min=False, show_max=False),
        bottom_axis=fch.ChartAxis(title=_axis_title("Frecuencia (Hz)"), show_labels=True, label_spacing=10),
        interactive=False,
        height=height,
    )
    return ft.Column(spacing=theme.Space.S, controls=[
        chart,
        ft.Row(wrap=True, spacing=theme.Space.M, controls=[
            _legend("ECG", theme.ECGSpectrum.CYAN),
            _legend("Respiración 0–0.5 Hz", theme.ECGSpectrum.ORANGE),
            _legend("P-T >0.5–5 Hz", theme.ECGSpectrum.YELLOW),
            _legend("QRS >5–15 Hz", theme.ECGSpectrum.GREEN),
            _legend("EMG >15 Hz", theme.ECGSpectrum.RED),
            _legend("BPM · Hz", ft.Colors.WHITE),
        ]),
    ])


def _legend(label: str, color: str) -> ft.Control:
    return ft.Row(tight=True, spacing=theme.Space.XS, controls=[
        ft.Container(width=10, height=3, bgcolor=color, border_radius=theme.Radius.PILL),
        ft.Text(label, style=theme.Text.MICRO, color=theme.Palette.GRAPH_MUTED),
    ])


def phase_chart(
    frequencies: tuple[float, ...],
    phase: tuple[float, ...],
    *,
    height: int = 320,
) -> ft.Control:
    """Unwrapped phase; NaN bins from the original 5% amplitude gate stay absent."""
    valid = [(float(f), float(value)) for f, value in zip(frequencies, phase)
             if math.isfinite(float(f)) and math.isfinite(float(value))]
    series: list[fch.LineChartData] = []
    segment: list[fch.LineChartDataPoint] = []
    previous_frequency: float | None = None
    for frequency, value in valid:
        if previous_frequency is not None and frequency - previous_frequency > 1.01:
            if len(segment) >= 2:
                series.append(fch.LineChartData(points=segment, color=theme.ECGSpectrum.PHASE,
                                                stroke_width=2, rounded_stroke_join=True, point=False))
            segment = []
        segment.append(fch.LineChartDataPoint(x=frequency, y=value))
        previous_frequency = frequency
    if len(segment) >= 2:
        series.append(fch.LineChartData(points=segment, color=theme.ECGSpectrum.PHASE,
                                        stroke_width=2, rounded_stroke_join=True, point=False))

    if valid:
        low = min(value for _frequency, value in valid)
        high = max(value for _frequency, value in valid)
        padding = max(0.25, (high - low) * 0.08)
        y_min, y_max = low - padding, high + padding
    else:
        y_min, y_max = -math.pi, math.pi
    chart = fch.LineChart(
        data_series=series,
        min_x=0, max_x=40, min_y=y_min, max_y=y_max,
        bgcolor=theme.Palette.MONITOR_BG,
        horizontal_grid_lines=fch.ChartGridLines(color=theme.Palette.MONITOR_GRID, width=1),
        vertical_grid_lines=fch.ChartGridLines(interval=5, color=theme.Palette.MONITOR_GRID, width=1),
        left_axis=fch.ChartAxis(title=_axis_title("Fase (rad)"), show_labels=True),
        bottom_axis=fch.ChartAxis(title=_axis_title("Frecuencia (Hz)"), show_labels=True, label_spacing=10),
        interactive=False,
        height=height,
    )
    return chart


def spectral_metrics(state) -> ft.Control:
    dominant = f"{state.spectrum_dominant_hz:.1f} Hz" if state.spectrum_dominant_hz is not None else "—"
    valid_bpm = state.bpm_instant
    if valid_bpm is not None and valid_bpm <= 0:
        valid_bpm = None
    bpm_label = f"{valid_bpm:.1f} BPM" if valid_bpm is not None else "BPM NO DISPONIBLE"
    bpm_frequency = f"{valid_bpm / 60:.3f} Hz" if valid_bpm is not None else "— Hz"
    auxiliary = (
        f"{state.spectrum_auxiliary_bpm:.1f} BPM"
        if state.spectrum_auxiliary_bpm is not None and state.spectrum_auxiliary_bpm > 0
        else "BPM NO DISPONIBLE"
    )
    return card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Indicadores espectrales", "El BPM principal procede de la detección QRS de Fase 8"),
        ft.Row(wrap=True, spacing=theme.Space.XL, run_spacing=theme.Space.S, controls=[
            ft.Text("Fs: 250 Hz", style=theme.Text.CAPTION),
            ft.Text("NFFT: 250", style=theme.Text.CAPTION),
            ft.Text("Resolución: 1 Hz/bin", style=theme.Text.CAPTION),
            ft.Text("Ventana: 1 s", style=theme.Text.CAPTION),
            ft.Text("Nyquist: 125 Hz", style=theme.Text.CAPTION),
            ft.Text("Vista: 0–40 Hz", style=theme.Text.CAPTION),
            ft.Text(f"Dominante: {dominant}", style=theme.Text.CAPTION, weight=ft.FontWeight.W_600),
            ft.Text(f"BPM Fase 8: {bpm_label} · {bpm_frequency}", style=theme.Text.CAPTION),
            ft.Text(f"Comparación calcular_fc(): {auxiliary}", style=theme.Text.CAPTION),
            ft.Text(f"Alineación: {state.spectrum_alignment}", style=theme.Text.CAPTION),
            ft.Text(
                f"Muestras: {state.spectrum_window_start_index}–{state.spectrum_window_end_index}"
                if state.spectrum_window_start_index is not None else "Muestras: —",
                style=theme.Text.CAPTION,
            ),
        ]),
        ft.Text(f"Estado: {state.spectrum_status}", style=theme.Text.CAPTION,
                color=theme.Palette.GREEN if state.spectrum_status.startswith("LISTO") else ft.Colors.ON_SURFACE_VARIANT),
        ft.Text("Ventana FFT de un segundo y paso de 1 Hz. Magnitud relativa normalizada (no volts); bandas orientativas. La máscara del 5% deja la fase no disponible en bins débiles. No es diagnóstico.",
                style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
    ]))
