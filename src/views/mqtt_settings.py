"""EMQX Cloud MQTT controls; all connection indicators come from real callbacks."""

import flet as ft

import theme
from components.screen import Screen
from config import routes, settings
from state import AppState, StateContext
from ui.components.widgets import card, section_heading, status_pill


_STATUS_COLORS = {
    "CONNECTED": theme.Palette.TEAL,
    "RECONNECTING": theme.Palette.YELLOW,
    "AUTHENTICATION_ERROR": ft.Colors.ERROR,
    "CONNECTION_ERROR": ft.Colors.ERROR,
    "ERROR": ft.Colors.ERROR,
}


def _info(label: str, value: str) -> ft.Control:
    return ft.Column(tight=True, spacing=theme.Space.XS, controls=[
        ft.Text(label, style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
        ft.Text(value, style=theme.Text.CAPTION, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE),
    ])


@ft.component
def MqttSettingsScreen():
    state: AppState = ft.use_context(StateContext)
    web_runtime = ft.context.page.web
    status_color = _STATUS_COLORS.get(state.mqtt_status, ft.Colors.OUTLINE)
    connected = state.mqtt_status == "CONNECTED"
    can_use_native_transport = not web_runtime

    details = ft.Row(wrap=True, spacing=theme.Space.XXL, run_spacing=theme.Space.L, controls=[
        _info("Host", state.mqtt_host),
        _info("Puerto", str(state.mqtt_port)),
        _info("Protocolo", state.mqtt_protocol),
        _info("Usuario MQTT", state.mqtt_username or "No configurado"),
        _info("Client ID", state.mqtt_client_id),
        _info("TLS", state.mqtt_tls_state),
    ])

    counters = ft.Row(wrap=True, spacing=theme.Space.XXL, run_spacing=theme.Space.L, controls=[
        _info("Última conexión", state.mqtt_last_connection),
        _info("Último envío", state.mqtt_last_published),
        _info("Mensajes enviados", str(state.mqtt_sent_count)),
        _info("Mensajes recibidos", str(state.mqtt_received_count)),
        _info("Errores de conexión", str(state.mqtt_connection_errors)),
        _info("Lotes descartados", str(state.mqtt_dropped_batches)),
        _info("Suscripción", state.mqtt_subscription_state),
        _info("Topic suscrito", state.mqtt_subscription_topic),
    ])

    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True, controls=[
            section_heading(
                "COMUNICACIÓN MQTT — EMQX CLOUD",
                "Cliente nativo MQTT/TLS; el estado CONNECTED solo aparece tras recibir CONNACK.",
            ),
            status_pill(state.mqtt_status, status_color, icon=ft.Icons.CLOUD_DONE if connected else ft.Icons.CLOUD_OFF),
        ])),
        card(ft.Column(spacing=theme.Space.L, controls=[
            section_heading("Configuración efectiva", "La contraseña se obtiene de MQTT_PASSWORD en el proceso y nunca se muestra aquí."),
            details,
            ft.Text("Modo navegador: MQTT deshabilitado; Flet Studio/Pyodide no usa TCP y no hay puente WSS con secretos seguro.",
                    style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT, visible=web_runtime),
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Operaciones", "EMQX real; no se simula conexión ni confirmación de publicación."),
            ft.Row(wrap=True, spacing=theme.Space.S, run_spacing=theme.Space.S, controls=[
                ft.FilledButton(content=ft.Text("CONECTAR"), icon=ft.Icons.CLOUD, disabled=not can_use_native_transport or connected,
                                on_click=state.mqtt.connect),
                ft.OutlinedButton(content=ft.Text("DESCONECTAR"), icon=ft.Icons.CLOUD_OFF, disabled=not connected,
                                  on_click=state.mqtt.disconnect),
                ft.OutlinedButton(content=ft.Text("PROBAR CONEXIÓN"), icon=ft.Icons.WIFI,
                                  disabled=not can_use_native_transport, on_click=state.mqtt.test_connection),
                ft.OutlinedButton(content=ft.Text("PUBLICAR MENSAJE DEMO"), icon=ft.Icons.SEND,
                                  disabled=not connected, on_click=state.mqtt.publish_demo),
                ft.OutlinedButton(content=ft.Text("SUSCRIBIRSE A TOPIC DE PRUEBA"), icon=ft.Icons.SUBSCRIPTIONS,
                                  disabled=not connected, on_click=state.mqtt.subscribe_test_topic),
            ]),
            ft.Text(state.mqtt_ui_feedback, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Text("QoS 0: el callback confirma el envío local de PUBLISH, no la recepción por otro suscriptor.",
                    style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Actividad MQTT", "Contadores del cliente y confirmaciones del broker."),
            counters,
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Separación de modos", "La prueba publicada no se conecta a AcquisitionService."),
            status_pill("MODO DEMOSTRACIÓN · MQTT", theme.Palette.YELLOW, icon=ft.Icons.SCIENCE),
            ft.Text("Publicación automática de ECG real: DESACTIVADA. El servicio de adquisición y el AD8232 no se modifican ni publican datos.",
                    style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
        card(ft.Column(spacing=theme.Space.S, controls=[
            section_heading("Diagnóstico del cliente", ""),
            ft.Text(state.mqtt_detail, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
    ])
    return Screen("Configuración MQTT", body, active_path=routes.MQTT, required_role=settings.ROLE_ADMIN)
