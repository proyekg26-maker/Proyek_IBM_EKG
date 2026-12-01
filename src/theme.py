"""Design tokens and institutional palette for the biomedical interface."""

import flet as ft

SEED = "#168EAA"


class Palette:
    NAVY = "#142033"
    SLATE = "#263F56"
    TEAL = "#168EAA"
    CYAN = "#00DCCB"
    BLUE = "#4385F5"
    WHITE = "#FFFFFF"
    CANVAS = "#F2F5F8"
    SOFT_TEAL = "#E8F8F7"
    YELLOW = "#FFD928"
    GREEN = "#24B47E"
    MUTED_ON_DARK = "#B8C5D1"
    SIDEBAR_MUTED = "#AFC0CF"
    SIDEBAR_DIVIDER = "#34485B"
    GRAPH_MUTED = "#B7CBD7"
    LOGIN_MUTED = "#C1CFD9"
    MONITOR_BG = "#08131D"
    MONITOR_GRID = "#1E3545"
    MONITOR_GRID_MAJOR = "#315166"
    MONITOR_TEXT = "#D9E6EF"


class ECGSpectrum:
    CYAN = ft.Colors.CYAN
    ORANGE = ft.Colors.ORANGE
    YELLOW = ft.Colors.YELLOW
    GREEN = ft.Colors.GREEN
    RED = ft.Colors.RED
    PHASE = ft.Colors.PURPLE


class Space:
    XS = 4
    S = 8
    M = 12
    L = 16
    XL = 24
    XXL = 32
    XXXL = 48


class Radius:
    S = 8
    M = 12
    L = 18
    XL = 24
    PILL = 99


class Text:
    DISPLAY = ft.TextThemeStyle.DISPLAY_SMALL
    TITLE = ft.TextThemeStyle.TITLE_MEDIUM
    BODY = ft.TextThemeStyle.BODY_MEDIUM
    LABEL = ft.TextThemeStyle.LABEL_MEDIUM
    MICRO = ft.TextStyle(size=10)
    CAPTION = ft.TextStyle(size=12)
    SMALL = ft.TextStyle(size=13)
    SECTION = ft.TextStyle(size=18)
    VALUE = ft.TextStyle(size=20)
    HEADING = ft.TextStyle(size=22)
    HERO = ft.TextStyle(size=28)


MAX_CONTENT_WIDTH = 1440
COMPACT_BREAKPOINT = 760


def build_theme() -> ft.Theme:
    return ft.Theme(color_scheme_seed=SEED)


def build_dark_theme() -> ft.Theme:
    return ft.Theme(color_scheme_seed=SEED)
