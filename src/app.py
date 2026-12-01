"""App component: global session state, responsive context, and route table."""

import flet as ft

import theme
from components.screen import CompactContext
from config import routes
from state import AppState, StateContext
from views.advanced import AdvancedScreen
from views.admin_dashboard import AdminDashboardScreen
from views.admin_monitoring import AdminMonitoringScreen
from views.history import HistoryScreen
from views.login import LoginScreen
from views.mqtt_settings import MqttSettingsScreen
from views.monitor import MonitorScreen
from views.patients import PatientsScreen
from views.register import RegisterScreen
from views.settings import GeneralSettingsScreen
from views.sensor_connection import SensorConnectionScreen
from views.user_dashboard import UserDashboardScreen

ROUTES = [
    ft.Route(component=LoginScreen),
    ft.Route(path="register", component=RegisterScreen),
    ft.Route(path="user", component=UserDashboardScreen),
    ft.Route(path="admin", component=AdminDashboardScreen, children=[
        ft.Route(path="monitoring", component=AdminMonitoringScreen),
    ]),
    ft.Route(path="patients", component=PatientsScreen),
    ft.Route(path="sensor", component=SensorConnectionScreen),
    ft.Route(path="monitor", component=MonitorScreen),
    ft.Route(path="advanced", component=AdvancedScreen),
    ft.Route(path="history", component=HistoryScreen),
    ft.Route(path="mqtt", component=MqttSettingsScreen),
    ft.Route(path="settings", component=GeneralSettingsScreen),
]


def _is_compact(width: float | None) -> bool:
    return not width or width < theme.COMPACT_BREAKPOINT


@ft.component
def App():
    page = ft.context.page
    state, _ = ft.use_state(lambda: AppState(ft.SharedPreferences(), web=page.web))
    ft.use_effect(state.load, [])
    ft.use_effect(lambda: state.close_mqtt, [])
    compact, set_compact = ft.use_state(lambda: _is_compact(page.width))

    def watch_window():
        def on_resize(event):
            set_compact(_is_compact(event.width))

        page.on_resize = on_resize
        return lambda: setattr(page, "on_resize", None)

    def apply_theme():
        page.theme_mode = ft.ThemeMode.DARK if state.dark_mode else ft.ThemeMode.LIGHT

    ft.use_effect(watch_window, [])
    ft.use_effect(apply_theme, [state.dark_mode])

    return StateContext(
        state,
        lambda: CompactContext(compact, lambda: ft.Router(ROUTES, manage_views=True)),
    )
