"""Advanced live ECG analysis: temporal QRS, reference magnitude, and phase."""

import flet as ft

import theme
from components.screen import Screen
from config import routes
from state import AppState, StateContext
from ui.components.widgets import card, section_heading, status_pill
from ui.monitor import signal_chart
from ui.spectral import magnitude_chart, phase_chart, spectral_metrics


@ft.component
def AdvancedScreen():
    state: AppState = ft.use_context(StateContext)
    tab, set_tab = ft.use_state("Temporal")
    feedback, set_feedback = ft.use_state("Pan–Tompkins procesa lotes continuos; no se reinicia al cambiar la ventana visual.")

    def set_window(event):
        try:
            state.configure_analysis_window(int(event.control.value.split()[0]))
            set_feedback("Ventana visual actualizada. El detector y el promedio RR conservaron su estado.")
        except (TypeError, ValueError):
            set_feedback("No se pudo cambiar la ventana de análisis.")

    def tab_button(label: str):
        selected = tab == label
        return ft.FilledButton(
            content=ft.Text(label),
            bgcolor=theme.Palette.TEAL if selected else ft.Colors.SURFACE,
            color=theme.Palette.WHITE if selected else ft.Colors.ON_SURFACE,
            on_click=lambda: set_tab(label),
        )

    def plot_card(title: str, filtered: bool) -> ft.Control:
        chart = signal_chart(
            state.raw_analysis_signal if not filtered else state.processed_ecg_signal,
            state.raw_sample_count,
            r_peak_indices=state.r_peak_indices,
            processed_values=state.processed_ecg_signal,
            processed_indices=state.processed_sample_indices,
            window_samples=state.analysis_window_samples,
            filtered=filtered,
            height=300,
        )
        return card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading(title, "Marcadores amarillos indican ondas R localizadas"),
            ft.Container(padding=theme.Space.S, border_radius=theme.Radius.M, bgcolor=theme.Palette.MONITOR_BG, content=chart),
        ]))

    if tab == "Temporal":
        plots = ft.Column(spacing=theme.Space.L, controls=[
            ft.Row(wrap=True, spacing=theme.Space.L, run_spacing=theme.Space.L, controls=[
                ft.Container(expand=True, min_width=360, content=plot_card("ECG original · ADC", False)),
                ft.Container(expand=True, min_width=360, content=plot_card("ECG procesado · pasa banda 5–15 Hz", True)),
            ]),
            card(ft.Column(spacing=theme.Space.M, controls=[
                section_heading("Ondas R detectadas", "Índice de muestra y tiempo nominal (índice / Fs); últimos 12 eventos"),
                ft.Row(wrap=True, spacing=theme.Space.S, controls=[
                    status_pill(f"QRS: {state.qrs_count}", theme.Palette.TEAL),
                    status_pill(f"ESTADO · {state.detector_status}", theme.Palette.GREEN if state.detector_initialized else theme.Palette.YELLOW),
                    status_pill(f"CALIDAD · {state.signal_quality}", theme.Palette.GREEN if state.signal_quality == "CALIDAD ACEPTABLE" else theme.Palette.YELLOW),
                ]),
                ft.Column(spacing=theme.Space.XS, controls=[
                    ft.Text(f"R · índice {index} · {index / state.sample_rate:.3f} s · t_monotónico {timestamp:.3f}", style=theme.Text.CAPTION)
                    for index, timestamp in list(zip(state.r_peak_indices, state.r_peak_timestamps))[-12:]
                ] or [ft.Text("Aún no hay complejos QRS válidos detectados.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT)]),
                ft.Column(spacing=theme.Space.XS, controls=[
                    ft.Text(warning, style=theme.Text.CAPTION, color=ft.Colors.ERROR)
                    for warning in state.quality_warnings
                ]),
            ])),
        ])
    elif tab == "Magnitud":
        qrs_bpm = state.bpm_instant
        plots = ft.Column(spacing=theme.Space.L, controls=[
            spectral_metrics(state),
            card(ft.Column(spacing=theme.Space.M, controls=[
                section_heading("Magnitud espectral ECG", "DFT manual de la ventana FIR mediana · 0–40 Hz · área relativa"),
                ft.Container(padding=theme.Space.S, border_radius=theme.Radius.M,
                             bgcolor=theme.Palette.MONITOR_BG,
                             content=magnitude_chart(state.spectrum_frequency, state.spectrum_magnitude,
                                                     bpm=qrs_bpm)),
            ])),
        ])
    else:
        plots = ft.Column(spacing=theme.Space.L, controls=[
            spectral_metrics(state),
            card(ft.Column(spacing=theme.Space.M, controls=[
                section_heading("Fase espectral ECG", "Ángulo complejo desenvolvido; bins por debajo del 5% se omiten"),
                ft.Container(padding=theme.Space.S, border_radius=theme.Radius.M,
                             bgcolor=theme.Palette.MONITOR_BG,
                             content=phase_chart(state.spectrum_frequency, state.spectrum_phase)),
            ])),
        ])

    controls = card(ft.Column(spacing=theme.Space.M, controls=[
        section_heading("Herramientas de análisis", "Ventana móvil configurable; Fs nominal fija en 250 Hz"),
        ft.Row(wrap=True, spacing=theme.Space.S, controls=[
            ft.Dropdown(
                label="Ventana de análisis",
                value=f"{state.analysis_window_seconds} s",
                options=[ft.DropdownOption(text=f"{seconds} s") for seconds in (5, 10, 15, 20)],
                on_select=set_window,
                width=220,
            ),
            ft.OutlinedButton(content=ft.Text("Zoom +"), on_click=lambda: set_feedback("Zoom visual pendiente de integración.")),
            ft.OutlinedButton(content=ft.Text("Cursores"), on_click=lambda: set_feedback("Cursores preparados como control de interfaz.")),
            ft.Text(f"{state.analysis_window_samples} muestras · Ts = 4 ms", style=theme.Text.CAPTION),
        ]),
        ft.Text(feedback, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
        ft.Text("La captura ADC original se conserva sin modificar. La cadena Fase 9 aplica mediana-3 y el FIR original sólo a una copia de análisis; Fase 8 mantiene su propio pasa banda/QRS. La vista espectral es experimental, sin validez diagnóstica.", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
    ]))
    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        card(ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            section_heading("Análisis ECG en tiempo real", "QRS, RR, BPM y calidad de señal"),
            ft.Row(wrap=True, tight=True, spacing=theme.Space.S, controls=[
                tab_button("Temporal"), tab_button("Magnitud"), tab_button("Fase"),
            ]),
        ])),
        plots,
        controls,
    ])
    return Screen("ECG Avanzado", body, active_path=routes.ADVANCED)
