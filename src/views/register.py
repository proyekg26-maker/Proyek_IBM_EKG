"""Registration screen backed by local account persistence."""

from dataclasses import replace
from typing import Callable

import flet as ft

import theme
from authentication.register import RegisterDraft, validate_registration
from components.screen import Screen
from config import routes, settings
from state import AppState, StateContext
from ui.components.widgets import card


def _field(label: str, value: str, name: str, errors: dict[str, str], on_edit: Callable, password: bool = False):
    return ft.TextField(
        key=f"register-{name}",
        label=label,
        value=value,
        password=password,
        can_reveal_password=password,
        error=errors.get(name),
        width=300,
        on_change=lambda e: on_edit(**{name: e.control.value}),
    )


def _role_card(label: str, icon: str, role: str, selected_role: str, on_select: Callable):
    selected = selected_role == role
    return ft.Container(
        width=180,
        padding=theme.Space.M,
        border_radius=theme.Radius.M,
        border=ft.Border.all(1, theme.Palette.TEAL if selected else ft.Colors.OUTLINE),
        bgcolor=ft.Colors.with_opacity(0.08, theme.Palette.TEAL) if selected else ft.Colors.SURFACE,
        ink=True,
        on_click=lambda: on_select(role=role),
        content=ft.Row(spacing=theme.Space.M, controls=[
            ft.Icon(icon, color=theme.Palette.TEAL if selected else ft.Colors.ON_SURFACE_VARIANT),
            ft.Text(label, style=theme.Text.SMALL, weight=ft.FontWeight.W_600 if selected else ft.FontWeight.NORMAL),
        ]),
    )


@ft.component
def RegistrationForm(
    draft: RegisterDraft,
    errors: dict[str, str],
    message: str,
    on_edit: Callable,
    on_submit: Callable,
    on_cancel: Callable,
):
    return card(ft.Column(
        spacing=theme.Space.M,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                _field("Nombre", draft.first_name, "first_name", errors, on_edit),
                _field("Apellido paterno", draft.paternal_name, "paternal_name", errors, on_edit),
                _field("Apellido materno", draft.maternal_name, "maternal_name", errors, on_edit),
            ]),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                _field("Correo electrónico", draft.email, "email", errors, on_edit),
                _field("Usuario", draft.username, "username", errors, on_edit),
            ]),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                _field("Contraseña", draft.password, "password", errors, on_edit, password=True),
                _field("Confirmar contraseña", draft.confirm_password, "confirm_password", errors, on_edit, password=True),
            ]),
            ft.Text("Perfil de acceso", style=theme.Text.CAPTION, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Row(wrap=True, spacing=theme.Space.M, controls=[
                _role_card("Usuario", ft.Icons.PERSON, settings.ROLE_USER, draft.role, on_edit),
                _role_card("Administrador", ft.Icons.ADMIN_PANEL_SETTINGS, settings.ROLE_ADMIN, draft.role, on_edit),
            ]),
            ft.TextField(
                key="register-admin-code",
                label="Código especial de administrador",
                value=draft.admin_code,
                password=True,
                can_reveal_password=True,
                visible=draft.role == settings.ROLE_ADMIN,
                on_change=lambda e: on_edit(admin_code=e.control.value),
            ),
            ft.Container(height=theme.Space.XL, content=ft.Text(message, color=ft.Colors.ERROR, style=theme.Text.CAPTION)),
            ft.Row(alignment=ft.MainAxisAlignment.END, controls=[
                ft.OutlinedButton(content=ft.Text("Cancelar"), on_click=on_cancel),
                ft.FilledButton(content=ft.Text("Crear cuenta"), icon=ft.Icons.PERSON_ADD, on_click=on_submit),
            ]),
        ],
    ), padding=theme.Space.XL)


@ft.component
def RegisterScreen():
    page = ft.context.page
    state: AppState = ft.use_context(StateContext)
    draft, set_draft = ft.use_state(RegisterDraft)
    submitted, set_submitted = ft.use_state(False)
    form_message, set_form_message = ft.use_state("")
    errors = validate_registration(draft) if submitted else {}

    def edit(**changes):
        set_draft(lambda previous: replace(previous, **changes))
        set_form_message("")

    async def submit():
        set_submitted(True)
        if validate_registration(draft):
            return
        success, message = await state.register(draft)
        if not success:
            set_form_message(message or "No se pudo completar el registro.")
            return
        page.navigate(routes.ADMIN_DASHBOARD if draft.role == settings.ROLE_ADMIN else routes.USER_DASHBOARD)

    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        ft.Row(spacing=theme.Space.M, controls=[
            ft.Container(width=46, height=46, border_radius=theme.Radius.M, bgcolor=theme.Palette.SOFT_TEAL, alignment=ft.Alignment.CENTER, content=ft.Icon(ft.Icons.PERSON_ADD, color=theme.Palette.TEAL)),
            ft.Column(expand=True, tight=True, controls=[
                ft.Text("Registro de usuario", style=theme.Text.HEADING, weight=ft.FontWeight.W_700),
                ft.Text("Completa tus datos para acceder al entorno biomédico.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=2),
            ]),
        ]),
        RegistrationForm(draft, errors, form_message, edit, submit, lambda: page.navigate(routes.LOGIN)),
        ft.Text("Las cuentas se guardan localmente en este navegador o dispositivo.", style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT),
    ])
    return Screen("Crear cuenta", body)
