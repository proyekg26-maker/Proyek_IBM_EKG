"""Persistent patient management screen with validation and searchable records."""

from dataclasses import replace
from datetime import date
from typing import Any, Callable

import flet as ft

import theme
from components.screen import Screen
from config import routes
from models import PatientDraft
from state import AppState, StateContext
from ui.components.widgets import card, empty_state, section_heading

SEX_OPTIONS = ("Femenino", "Masculino", "Intersexual", "Prefiere no decir")


def _draft_from_patient(patient: dict[str, Any]) -> PatientDraft:
    return PatientDraft(
        identificador_paciente=str(patient.get("identificador_paciente", "")),
        nombre=str(patient.get("nombre", "")),
        apellido_paterno=str(patient.get("apellido_paterno", "")),
        apellido_materno=str(patient.get("apellido_materno", "")),
        edad=str(patient.get("edad", "")),
        fecha_nacimiento=str(patient.get("fecha_nacimiento", "")),
        sexo=str(patient.get("sexo", "")),
        observaciones=str(patient.get("observaciones", "")),
    )


@ft.component
def PatientEditor(
    draft: PatientDraft,
    errors: dict[str, str],
    editing: bool,
    on_change: Callable,
    on_save: Callable,
    on_clear: Callable,
    on_pick_date: Callable,
    message: str,
):
    return card(ft.Column(
        spacing=theme.Space.M,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            section_heading("Ficha del paciente", "Identificación clínica y datos demográficos"),
            ft.Row(wrap=True, spacing=theme.Space.M, run_spacing=theme.Space.S, controls=[
                ft.TextField(key="patient-identifier", label="ID del paciente", value=draft.identificador_paciente, width=230, error=errors.get("identificador_paciente"), on_change=lambda e: on_change(identificador_paciente=e.control.value)),
                ft.TextField(key="patient-first-name", label="Nombre", value=draft.nombre, width=230, error=errors.get("nombre"), on_change=lambda e: on_change(nombre=e.control.value)),
                ft.TextField(key="patient-paternal-surname", label="Apellido paterno", value=draft.apellido_paterno, width=230, error=errors.get("apellido_paterno"), on_change=lambda e: on_change(apellido_paterno=e.control.value)),
                ft.TextField(key="patient-maternal-surname", label="Apellido materno", value=draft.apellido_materno, width=230, on_change=lambda e: on_change(apellido_materno=e.control.value)),
                ft.TextField(key="patient-age", label="Edad", value=draft.edad, width=130, keyboard_type=ft.KeyboardType.NUMBER, error=errors.get("edad"), on_change=lambda e: on_change(edad=e.control.value)),
                ft.TextField(key="patient-birth-date", label="Fecha de nacimiento", value=draft.fecha_nacimiento, width=230, read_only=True, suffix_icon=ft.Icons.CALENDAR_MONTH, error=errors.get("fecha_nacimiento"), on_click=on_pick_date),
                ft.Dropdown(key="patient-sex", label="Sexo", value=draft.sexo or None, width=230, options=[ft.DropdownOption(key=option, text=option) for option in SEX_OPTIONS], error_text=errors.get("sexo"), on_select=lambda e: on_change(sexo=e.control.value)),
            ]),
            ft.TextField(key="patient-notes", label="Observaciones", value=draft.observaciones, multiline=True, min_lines=2, max_lines=4, on_change=lambda e: on_change(observaciones=e.control.value)),
            ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text(message, style=theme.Text.CAPTION, color=ft.Colors.ON_SURFACE_VARIANT, expand=True),
                ft.OutlinedButton(content=ft.Text("Cancelar edición" if editing else "Limpiar"), on_click=on_clear),
                ft.FilledButton(content=ft.Text("Guardar cambios" if editing else "Crear paciente"), icon=ft.Icons.SAVE, on_click=on_save),
            ]),
        ],
    ), padding=theme.Space.XL)


@ft.component
def PatientTableRow(patient: dict[str, Any], on_edit: Callable, on_delete: Callable):
    patient_id = patient["id"]

    def edit():
        on_edit(patient_id)

    def delete():
        on_delete(patient_id)

    surnames = " ".join(part for part in (patient.get("apellido_paterno", ""), patient.get("apellido_materno", "")) if part)
    return ft.DataRow(cells=[
        ft.DataCell(ft.Text(patient.get("identificador_paciente", ""))),
        ft.DataCell(ft.Text(patient.get("nombre", ""))),
        ft.DataCell(ft.Text(surnames or "—")),
        ft.DataCell(ft.Text(str(patient.get("edad", "—")))),
        ft.DataCell(ft.Text(patient.get("fecha_nacimiento") or "—")),
        ft.DataCell(ft.Text(patient.get("sexo", "—"))),
        ft.DataCell(ft.Text(patient.get("observaciones") or "—", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)),
        ft.DataCell(ft.Text(patient.get("fecha_registro", "")[:10] or "—")),
        ft.DataCell(ft.Row(tight=True, controls=[
            ft.IconButton(icon=ft.Icons.EDIT, tooltip="Editar paciente", on_click=edit),
            ft.IconButton(icon=ft.Icons.DELETE, tooltip="Eliminar paciente", icon_color=ft.Colors.ERROR, on_click=delete),
        ])),
    ])


@ft.component
def PatientTable(patients: list[dict[str, Any]], query: str, on_query_change: Callable, on_edit: Callable, on_delete: Callable):
    rows = [PatientTableRow(patient, on_edit, on_delete, key=patient["id"]) for patient in patients]
    listing = ft.Row(scroll=ft.ScrollMode.AUTO, controls=[ft.DataTable(
        columns=[ft.DataColumn(ft.Text(label)) for label in (
            "ID", "Nombre", "Apellidos", "Edad", "Nacimiento", "Sexo", "Observaciones", "Registro", "Acciones"
        )],
        rows=rows,
        column_spacing=theme.Space.L,
        data_row_min_height=theme.Space.XXL + theme.Space.M,
    )]) if rows else empty_state(
        "Sin resultados" if query.strip() else "Aún no hay pacientes",
        "Prueba otra búsqueda." if query.strip() else "Crea la primera ficha para comenzar el registro clínico.",
        ft.Icons.GROUPS,
    )
    return card(ft.Column(spacing=theme.Space.M, controls=[
        ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            section_heading("Pacientes registrados", f"{len(patients)} resultado(s)"),
            ft.TextField(key="patient-search", label="Buscar paciente", value=query, prefix_icon=ft.Icons.SEARCH, width=260, on_change=lambda e: on_query_change(e.control.value)),
        ]),
        listing,
    ]), padding=theme.Space.XL)


@ft.component
def PatientsScreen():
    state: AppState = ft.use_context(StateContext)
    owner_id = (state.current_user or {}).get("id")
    ft.use_effect(state.load_current_user_patients, [owner_id])
    draft, set_draft = ft.use_state(PatientDraft)
    editing_id, set_editing_id = ft.use_state(None)
    query, set_query = ft.use_state("")
    submitted, set_submitted = ft.use_state(False)
    message, set_message = ft.use_state("")
    delete_target, set_delete_target = ft.use_state(None)
    picking_date, set_picking_date = ft.use_state(False)
    errors = state.validate_patient(draft, editing_id) if submitted else {}

    def change_draft(**changes):
        set_draft(lambda previous: replace(previous, **changes))
        set_message("")

    def clear_form():
        set_draft(PatientDraft())
        set_editing_id(None)
        set_submitted(False)
        set_message("")

    def edit_patient(patient_id: str):
        patient = next((item for item in state.patients if item["id"] == patient_id), None)
        if patient:
            set_draft(_draft_from_patient(patient))
            set_editing_id(patient_id)
            set_submitted(False)
            set_message(f"Editando ficha {patient['identificador_paciente']}.")

    async def save_patient():
        set_submitted(True)
        if state.validate_patient(draft, editing_id):
            return
        try:
            was_editing = bool(editing_id)
            await state.save_patient(draft, editing_id)
            set_draft(PatientDraft())
            set_editing_id(None)
            set_submitted(False)
            set_message("Paciente actualizado." if was_editing else "Paciente creado y guardado localmente.")
        except Exception as error:
            set_message(f"No se pudo guardar el paciente: {error}")

    async def confirm_delete():
        if delete_target:
            try:
                await state.delete_patient(delete_target)
                if editing_id == delete_target:
                    clear_form()
                set_message("Paciente eliminado.")
            except Exception as error:
                set_message(f"No se pudo eliminar: {error}")
        set_delete_target(None)

    def choose_birth_date(event):
        value = event.control.value
        if value:
            change_draft(fecha_nacimiento=value.astimezone().date().isoformat())
        set_picking_date(False)

    current_birth_date = date.fromisoformat(draft.fecha_nacimiento) if draft.fecha_nacimiento else date.today()
    dialog = (
        ft.DatePicker(
            value=current_birth_date,
            first_date=date(1900, 1, 1),
            last_date=date.today(),
            help_text="Fecha de nacimiento",
            confirm_text="Seleccionar",
            cancel_text="Cancelar",
            on_change=choose_birth_date,
            on_dismiss=lambda: set_picking_date(False),
        ) if picking_date else
        ft.AlertDialog(
            modal=True,
            title=ft.Text("Eliminar paciente"),
            content=ft.Text("Esta acción elimina la ficha guardada localmente y no se puede deshacer."),
            actions=[
                ft.TextButton(content=ft.Text("Cancelar"), on_click=lambda: set_delete_target(None)),
                ft.FilledButton(content=ft.Text("Eliminar"), icon=ft.Icons.DELETE, on_click=confirm_delete),
            ],
            on_dismiss=lambda: set_delete_target(None),
        ) if delete_target else None
    )
    ft.use_dialog(dialog)

    filtered = state.filter_patients(query)
    persistence_warning = ft.Container(
        visible=state.data_status == "error",
        padding=theme.Space.M,
        border_radius=theme.Radius.M,
        bgcolor=ft.Colors.with_opacity(0.1, ft.Colors.ERROR),
        content=ft.Text(f"No se pudieron cargar los datos locales: {state.data_error}", color=ft.Colors.ERROR, style=theme.Text.CAPTION),
    )
    body = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=theme.Space.L, controls=[
        persistence_warning,
        PatientEditor(draft, errors, bool(editing_id), change_draft, save_patient, clear_form, lambda: set_picking_date(True), message),
        PatientTable(filtered, query, set_query, edit_patient, set_delete_target),
    ])
    return Screen("Gestión de Pacientes", body, active_path=routes.PATIENTS)
