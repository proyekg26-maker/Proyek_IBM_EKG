"""Reusable status presentation helpers for serial/sensor screens."""

import flet as ft

import theme


def indicator_color(value: str) -> str:
    if value == "connected" or value == "running":
        return theme.Palette.GREEN
    if value in ("waiting", "available", "paused", "lead_off"):
        return theme.Palette.YELLOW
    return ft.Colors.ERROR


def indicator_label(value: str) -> str:
    return {
        "connected": "CONECTADO",
        "simulated": "SIMULADO · DEMO",
        "lead_off": "ELECTRODOS DESCONECTADOS",
        "waiting": "ESPERANDO DATOS",
        "available": "DISPONIBLE",
        "unavailable": "NO DISPONIBLE EN WEB",
        "disconnected": "DESCONECTADO",
        "stopped": "DETENIDO",
        "running": "ADQUIRIENDO",
        "paused": "PAUSADO",
        "error": "ERROR",
    }.get(value, value.upper())
