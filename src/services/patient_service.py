"""Patient validation and use cases, independent of the Flet views."""

from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

from database.patients_db import PatientsDatabase
from models import PatientDraft
from config.settings import ROLE_ADMIN


def validate_patient(
    draft: PatientDraft,
    patients: list[dict[str, Any]],
    editing_id: str | None = None,
) -> dict[str, str]:
    errors: dict[str, str] = {}
    identifier = draft.identificador_paciente.strip().casefold()
    if not identifier:
        errors["identificador_paciente"] = "Ingresa el identificador del paciente."
    elif any(
        p.get("identificador_paciente", "").strip().casefold() == identifier
        and p.get("id") != editing_id
        for p in patients
    ):
        errors["identificador_paciente"] = "Ya existe un paciente con este identificador."

    for field_name, label, value in (
        ("nombre", "nombre", draft.nombre),
        ("apellido_paterno", "apellido paterno", draft.apellido_paterno),
    ):
        if not value.strip():
            errors[field_name] = f"Ingresa el {label}."

    try:
        age = int(draft.edad.strip())
        if age < 0 or age > 130:
            raise ValueError
    except ValueError:
        errors["edad"] = "Ingresa una edad entre 0 y 130 años."

    if not draft.sexo.strip():
        errors["sexo"] = "Selecciona una opción."
    if draft.fecha_nacimiento.strip():
        try:
            birth_date = date.fromisoformat(draft.fecha_nacimiento.strip())
            if birth_date > date.today():
                errors["fecha_nacimiento"] = "La fecha no puede estar en el futuro."
        except ValueError:
            errors["fecha_nacimiento"] = "Usa una fecha válida en formato AAAA-MM-DD."
    return errors


def filter_patients(patients: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    normalized = query.strip().casefold()
    if not normalized:
        return patients
    return [
        patient
        for patient in patients
        if normalized in " ".join(str(value) for value in patient.values()).casefold()
    ]


class PatientService:
    def __init__(self, database: PatientsDatabase):
        self._database = database

    @staticmethod
    def _require_owner(actor: dict | None, owner_id: str) -> None:
        if not actor or not actor.get("id"):
            raise PermissionError("Se requiere una sesión autenticada.")
        if actor.get("role") != ROLE_ADMIN and actor.get("id") != owner_id:
            raise PermissionError("No tienes permiso para consultar datos de otra cuenta.")

    async def list_patients(self, *, owner_id: str) -> list[dict[str, Any]]:
        """List only explicitly owned records; legacy ownerless records stay hidden."""
        if not owner_id:
            return []
        patients = await self._database.list_patients()
        owned = [p for p in patients if p.get("owner_id") == owner_id]
        return sorted(owned, key=lambda p: p.get("fecha_registro", ""), reverse=True)

    async def list_patients_for_admin(self, actor: dict, *, owner_id: str) -> list[dict[str, Any]]:
        self._require_owner(actor, owner_id)
        if actor.get("role") != ROLE_ADMIN:
            raise PermissionError("Solo administración puede consultar fichas de otras cuentas.")
        return await self.list_patients(owner_id=owner_id)

    async def search_patients(self, query: str, *, owner_id: str) -> list[dict[str, Any]]:
        return filter_patients(await self.list_patients(owner_id=owner_id), query)

    async def save_patient(
        self,
        draft: PatientDraft,
        *,
        owner_id: str,
        editing_id: str | None = None,
    ) -> dict[str, Any]:
        if not owner_id:
            raise PermissionError("Se requiere una cuenta propietaria.")
        patients = await self._database.list_patients()
        owned = [p for p in patients if p.get("owner_id") == owner_id]
        existing = next((p for p in patients if p.get("id") == editing_id), None) if editing_id else None
        if editing_id and (existing is None or existing.get("owner_id") != owner_id):
            raise PermissionError("La ficha no pertenece a la cuenta activa.")
        errors = validate_patient(draft, owned, editing_id)
        if errors:
            raise ValueError(" ".join(errors.values()))

        record = {
            "id": existing["id"] if existing else uuid4().hex,
            "owner_id": owner_id,
            "identificador_paciente": draft.identificador_paciente.strip(),
            "nombre": draft.nombre.strip(),
            "apellido_paterno": draft.apellido_paterno.strip(),
            "apellido_materno": draft.apellido_materno.strip(),
            "edad": int(draft.edad.strip()),
            "fecha_nacimiento": draft.fecha_nacimiento.strip(),
            "sexo": draft.sexo.strip(),
            "observaciones": draft.observaciones.strip(),
            "fecha_registro": existing.get("fecha_registro") if existing else datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if existing:
            patients = [record if p.get("id") == editing_id else p for p in patients]
        else:
            patients.append(record)
        await self._database.save_patients(patients)
        return dict(record)

    async def delete_patient(self, patient_id: str, *, owner_id: str) -> None:
        patients = await self._database.list_patients()
        existing = next((p for p in patients if p.get("id") == patient_id), None)
        if existing is None:
            return
        if existing.get("owner_id") != owner_id:
            raise PermissionError("La ficha no pertenece a la cuenta activa.")
        await self._database.save_patients([p for p in patients if p.get("id") != patient_id])
