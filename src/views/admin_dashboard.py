"""Role-gated administrator overview with account-scoped details and filters."""

import flet as ft

import theme
from components.screen import Screen
from config import routes, settings
from state import AppState, StateContext
from ui.components.widgets import card, metric_card, section_heading, status_pill


@ft.component

def AdminDashboardScreen():
    state: AppState = ft.use_context(StateContext)
    actor = state.current_user
    query, set_query = ft.use_state("")
    role_filter, set_role_filter = ft.use_state("TODOS")
    connection_filter, set_connection_filter = ft.use_state("TODOS")
    selected_id, set_selected_id = ft.use_state("")
    detail, set_detail = ft.use_state(None)
    detail_error, set_detail_error = ft.use_state("")

    if actor and actor.get("role") == settings.ROLE_ADMIN:
        summary = state.admin_service.dashboard_summary(actor)
        all_users = state.admin_service.list_users(actor)
    else:
        summary = {}
        all_users = []

    filtered_users = [
        user for user in all_users
        if (not query.strip() or query.strip().casefold() in " ".join((
            user["id"], user["username"], user["name"], user["role"],
        )).casefold())
        and (role_filter == "TODOS" or user["role"] == role_filter)
        and (connection_filter == "TODOS" or user["connection_status"] == connection_filter)
    ]

    async def load_detail():
        if not actor or actor.get("role") != settings.ROLE_ADMIN or not selected_id:
            set_detail(None)
            set_detail_error("")
            return
        try:
            result = await state.admin_service.user_detail(actor, selected_id)
            set_detail(result)
            set_detail_error("")
        except Exception as error:
            set_detail(None)
            set_detail_error(str(error))

    ft.use_effect(load_detail, [selected_id, state.admin_revision, actor.get("id") if actor else None])

    rows = [
        ft.DataRow(cells=[
            ft.DataCell(ft.Text(user["id"], selectable=True)),
            ft.DataCell(ft.Text(user["username"])),
            ft.DataCell(ft.Text(user["role"])),
            ft.DataCell(ft.Text(user["account_status"])),
            ft.DataCell(ft.Text(user["connection_status"])),
            ft.DataCell(ft.Text(str(user["device_count"]))),
            ft.DataCell(ft.Text(user["last_activity"])),
            ft.DataCell(ft.Text(user["acquisition_status"])),
        ])
        for user in filtered_users
    ]
    table = ft.DataTable(
        columns=[ft.DataColumn(ft.Text(label)) for label in (
            "ID interno", "Cuenta", "Rol", "Cuenta", "Conexión", "Dispositivos", "Última actividad UTC", "Adquisición",
        )],
        rows=rows,
        column_spacing=theme.Space.M,
        data_row_min_height=theme.Space.XXL,
    )

    detail_controls = [ft.Text("Selecciona una cuenta para consultar su detalle autorizado.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT)]
    if selected_id and detail:
        account = detail["account"]
        patients = detail["patients"]
        devices = detail["devices"]
        detail_controls = [
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                status_pill("DEMO" if detail["is_demo"] else "CUENTA LOCAL", theme.Palette.YELLOW if detail["is_demo"] else theme.Palette.TEAL),
                status_pill(f"CONEXIÓN · {detail['connection_status']}", theme.Palette.TEAL if detail["connection_status"] == "CONNECTED" else theme.Palette.YELLOW),
                status_pill(f"ADQUISICIÓN · {detail['acquisition_status']}", theme.Palette.BLUE),
            ]),
            ft.Text(f"{account.get('name', account['username'])} · {account['username']} · {account['role']}", style=theme.Text.SMALL),
            ft.Text(f"Correo de cuenta: {account.get('email') or 'No disponible'}", style=theme.Text.CAPTION),
            ft.Text("Pacientes autorizados: " + (", ".join(
                f"{p.get('identificador_paciente', '—')} · {p.get('nombre', '')} {p.get('apellido_paterno', '')}" for p in patients
            ) if patients else "ninguno"), style=theme.Text.CAPTION, selectable=True),
            ft.Text("Dispositivos: " + (", ".join(
                f"{device['device_id']} ({device['source']} · {device['status']})" for device in devices
            ) if devices else "ninguno registrado"), style=theme.Text.CAPTION, selectable=True),
            ft.Text("Flujos: " + (", ".join(
                f"{stream['device_id']} · seq {stream['sequence']} · {stream['signal_source']} · {stream['acquisition_status']}"
                for stream in detail["streams"]
            ) if detail["streams"] else "sin flujo recibido"), style=theme.Text.CAPTION, selectable=True),
        ]
    elif detail_error:
        detail_controls = [ft.Text(f"No se pudo cargar el detalle: {detail_error}", color=ft.Colors.ERROR)]

    content = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True, controls=[
            ft.Column(tight=True, controls=[
                ft.Text("Administrador global", style=theme.Text.HEADING, weight=ft.FontWeight.W_700),
                ft.Text("Cuentas, dispositivos y sesiones; los flujos sintéticos se identifican como DEMO.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
            ]),
            status_pill("ADMINISTRADOR", theme.Palette.TEAL, icon=ft.Icons.ADMIN_PANEL_SETTINGS),
        ]),
        ft.Row(wrap=True, spacing=theme.Space.M, run_spacing=theme.Space.M, controls=[
            metric_card("Usuarios registrados", str(summary.get("registered_users", 0)), ft.Icons.GROUPS, theme.Palette.BLUE, f"{summary.get('demo_users', 0)} cuentas DEMO separadas"),
            metric_card("Conectados reales", str(summary.get("connected_users", 0)), ft.Icons.PEOPLE_ALT, theme.Palette.GREEN, f"{summary.get('demo_connections', 0)} estado(s) DEMO"),
            metric_card("Dispositivos activos", str(summary.get("active_devices", 0)), ft.Icons.SENSORS, theme.Palette.TEAL, f"{summary.get('demo_devices', 0)} dispositivo(s) DEMO"),
            metric_card("Sesiones en ejecución", str(summary.get("running_sessions", 0)), ft.Icons.MONITOR_HEART, theme.Palette.CYAN, f"{summary.get('demo_sessions', 0)} sesión(es) DEMO"),
            metric_card("Broker MQTT", "NO VALIDADO", ft.Icons.CLOUD_OFF, theme.Palette.YELLOW, "Sin CONNACK global validado"),
        ]),
        card(ft.Column(spacing=theme.Space.M, controls=[
            ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                section_heading("Usuarios del sistema", f"{len(filtered_users)} de {len(all_users)} cuentas · sin secretos"),
                ft.OutlinedButton(content=ft.Text("Monitoreo multiusuario"), icon=ft.Icons.MONITOR_HEART, on_click=lambda: ft.context.page.navigate(routes.ADMIN_MONITORING)),
            ]),
            ft.Row(wrap=True, spacing=theme.Space.S, controls=[
                ft.TextField(label="Buscar ID o cuenta", value=query, prefix_icon=ft.Icons.SEARCH, width=240, on_change=lambda e: set_query(e.control.value)),
                ft.Dropdown(label="Rol", value=role_filter, width=190, options=[ft.DropdownOption(text=item) for item in ("TODOS", settings.ROLE_ADMIN, settings.ROLE_USER)], on_select=lambda e: set_role_filter(e.control.value)),
                ft.Dropdown(label="Conexión", value=connection_filter, width=190, options=[ft.DropdownOption(text=item) for item in ("TODOS", "CONNECTED", "DISCONNECTED", "DEMO")], on_select=lambda e: set_connection_filter(e.control.value)),
            ]),
            ft.Row(scroll=ft.ScrollMode.AUTO, controls=[table]) if rows else ft.Text("No hay cuentas que coincidan con los filtros."),
            ft.Text("Las cuentas DEMO son fixtures del panel. El almacenamiento actual es local y no constituye un backend multi-tenant seguro.", style=theme.Text.MICRO, color=ft.Colors.ON_SURFACE_VARIANT),
        ])),
        card(ft.Column(spacing=theme.Space.M, controls=[
            section_heading("Detalle de cuenta", "Los registros de pacientes se consultan con rol y propietario comprobados en el servicio"),
            ft.Dropdown(label="Seleccionar cuenta", value=selected_id or None, width=320,
                        options=[ft.DropdownOption(key=user["id"], text=f"{user['username']} · {user['role']} · {user['account_status']}") for user in all_users],
                        on_select=lambda e: set_selected_id(e.control.value or ""), hint_text="Elige una cuenta"),
            *detail_controls,
        ])),
        ft.Text("Solo DEMO está disponible para flujos multiusuario en esta etapa. MQTT real y ACL de EMQX siguen pendientes de validación con broker y credenciales configuradas.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
    ])
    return Screen("Administrador global", content, active_path=routes.ADMIN_DASHBOARD, required_role=settings.ROLE_ADMIN)
