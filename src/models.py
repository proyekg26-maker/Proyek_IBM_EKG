"""Immutable form drafts shared by domain services and declarative views."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PatientDraft:
    identificador_paciente: str = ""
    nombre: str = ""
    apellido_paterno: str = ""
    apellido_materno: str = ""
    edad: str = ""
    fecha_nacimiento: str = ""
    sexo: str = ""
    observaciones: str = ""
