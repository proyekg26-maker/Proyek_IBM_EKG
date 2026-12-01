"""Flet entry point for the PROYEK_IBM visual prototype."""

import logging

import flet as ft

import theme
from app import App
from config.settings import APP_NAME

LOG_LEVEL = logging.INFO
logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("app").setLevel(LOG_LEVEL)


def main(page: ft.Page):
    page.title = APP_NAME
    page.theme = theme.build_theme()
    page.dark_theme = theme.build_dark_theme()
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = ft.Colors.SURFACE
    page.render_views(App)


ft.run(main)
