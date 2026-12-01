"""Reusable visual primitives for the biomedical desktop interface."""

import flet as ft

import theme


def card(content: ft.Control, *, padding: int = theme.Space.L, width: int | None = None) -> ft.Container:
    return ft.Container(
        width=width,
        padding=padding,
        border_radius=theme.Radius.L,
        bgcolor=ft.Colors.SURFACE,
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        shadow=ft.BoxShadow(
            blur_radius=18,
            spread_radius=0,
            color=ft.Colors.with_opacity(0.07, ft.Colors.BLACK),
        ),
        content=content,
    )


def section_heading(title: str, subtitle: str | None = None) -> ft.Control:
    controls = [ft.Text(title, style=theme.Text.SECTION, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE)]
    if subtitle:
        controls.append(ft.Text(subtitle, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT))
    return ft.Column(tight=True, spacing=theme.Space.XS, controls=controls)


def status_pill(label: str, color: str, *, icon: str | None = None) -> ft.Control:
    leading = ft.Icon(icon, size=14, color=color) if icon else ft.Container(
        width=7, height=7, border_radius=theme.Radius.PILL, bgcolor=color
    )
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=theme.Space.M, vertical=theme.Space.S),
        border_radius=theme.Radius.L,
        bgcolor=ft.Colors.with_opacity(0.1, color),
        content=ft.Row(tight=True, spacing=theme.Space.S, controls=[
            leading,
            ft.Text(label, style=theme.Text.MICRO, weight=ft.FontWeight.W_600, color=color),
        ]),
    )


def metric_card(label: str, value: str, icon: str, accent: str, detail: str = "") -> ft.Control:
    detail_control = ft.Text(detail, style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT) if detail else ft.Container(height=0)
    return card(
        ft.Row(spacing=theme.Space.M, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(
                width=44,
                height=44,
                border_radius=theme.Radius.M,
                bgcolor=ft.Colors.with_opacity(0.12, accent),
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(icon, size=22, color=accent),
            ),
            ft.Column(tight=True, spacing=theme.Space.XS, controls=[
                ft.Text(label, style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text(value, style=theme.Text.VALUE, weight=ft.FontWeight.W_700, color=ft.Colors.ON_SURFACE),
                detail_control,
            ]),
        ]),
        padding=theme.Space.M,
        width=228,
    )


def empty_state(title: str, detail: str, icon: str = ft.Icons.INBOX_OUTLINED) -> ft.Control:
    return ft.Container(
        padding=theme.Space.XXL,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=theme.Space.M, controls=[
            ft.Icon(icon, size=34, color=theme.Palette.TEAL),
            ft.Text(title, style=theme.Text.BODY, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE),
            ft.Text(detail, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER),
        ]),
    )


def placeholder_plot(title: str, note: str = "Esperando adquisición") -> ft.Control:
    return ft.Container(
        height=272,
        border_radius=theme.Radius.M,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Stack(expand=True, controls=[
            ft.Image(src="ecg_placeholder.svg", fit=ft.BoxFit.COVER),
            ft.Container(alignment=ft.Alignment.TOP_LEFT, padding=theme.Space.M, content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(title, style=theme.Text.MICRO, weight=ft.FontWeight.W_600, color=theme.Palette.WHITE),
                    ft.Text(note, style=theme.Text.MICRO, color=theme.Palette.GRAPH_MUTED),
                ],
            )),
        ]),
    )
