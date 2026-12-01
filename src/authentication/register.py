"""Registration form draft and lightweight prototype validation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RegisterDraft:
    first_name: str = ""
    paternal_name: str = ""
    maternal_name: str = ""
    email: str = ""
    username: str = ""
    password: str = ""
    confirm_password: str = ""
    role: str = "Usuario"
    admin_code: str = ""


def validate_registration(draft: RegisterDraft) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not draft.first_name.strip():
        errors["first_name"] = "Ingresa tu nombre."
    if not draft.paternal_name.strip():
        errors["paternal_name"] = "Ingresa el apellido paterno."
    if "@" not in draft.email or "." not in draft.email.rsplit("@", 1)[-1]:
        errors["email"] = "Ingresa un correo válido."
    if len(draft.username.strip()) < 3:
        errors["username"] = "Usa al menos 3 caracteres."
    if len(draft.password) < 8:
        errors["password"] = "Usa al menos 8 caracteres."
    if draft.password != draft.confirm_password:
        errors["confirm_password"] = "Las contraseñas no coinciden."
    return errors
