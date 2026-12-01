"""Local account directory and authentication helpers.

Stored password digests use temporary SHA-256 for Pyodide compatibility; replace
this policy with Argon2 before using accounts outside a controlled prototype.
"""

from datetime import datetime, timezone
from uuid import uuid4

from authentication.security import hash_password, verify_password
from config.settings import ADMIN_REGISTRATION_CODE, ROLE_ADMIN, ROLE_USER


class LoginManager:
    def __init__(self):
        self.users: dict[str, dict[str, str]] = {}
        self._add_account(
            "Administrador", "Demo", "", "admin@proyek-ibm.local", "admin", "admin123", ROLE_ADMIN
        )
        self._add_account(
            "Usuario", "Demo", "", "usuario@proyek-ibm.local", "usuario", "usuario123", ROLE_USER
        )

    def authenticate(self, username: str, password: str):
        username_key = username.strip().lower()
        account = self.users.get(username_key)
        if account is None or not verify_password(password, account["password_hash"]):
            return False, None
        return True, self.public_user(username_key)

    def register(
        self,
        *,
        first_name: str,
        paternal_surname: str,
        maternal_surname: str,
        username: str,
        password: str,
        email: str,
        role: str,
        admin_code: str = "",
    ) -> tuple[bool, str | None]:
        username_key = username.strip().lower()
        if username_key in self.users:
            return False, "Ese nombre de usuario ya está registrado."
        if role == ROLE_ADMIN and admin_code != ADMIN_REGISTRATION_CODE:
            return False, "El código de administrador no es válido."
        if role not in {ROLE_USER, ROLE_ADMIN}:
            return False, "Selecciona un perfil válido."
        if any(account["correo"].casefold() == email.strip().casefold() for account in self.users.values()):
            return False, "Ese correo ya está registrado."
        self._add_account(
            first_name.strip(),
            paternal_surname.strip(),
            maternal_surname.strip(),
            email.strip().lower(),
            username_key,
            password,
            role,
        )
        return True, None

    def _add_account(self, first_name, paternal_surname, maternal_surname, email, username, password, role):
        self.users[username] = {
            "id": uuid4().hex,
            "nombre": first_name,
            "apellido_paterno": paternal_surname,
            "apellido_materno": maternal_surname,
            "correo": email,
            "username": username,
            "rol": role,
            "fecha_creacion": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "password_hash": hash_password(password),
        }

    def load_records(self, records: list[dict[str, str]]) -> None:
        loaded = {}
        for record in records:
            username = str(record.get("username", "")).strip().lower()
            if not username or not record.get("password_hash"):
                continue
            loaded[username] = {
                "id": str(record.get("id") or uuid4().hex),
                "nombre": str(record.get("nombre", "")),
                "apellido_paterno": str(record.get("apellido_paterno", "")),
                "apellido_materno": str(record.get("apellido_materno", "")),
                "correo": str(record.get("correo", "")),
                "username": username,
                "rol": str(record.get("rol", ROLE_USER)),
                "fecha_creacion": str(record.get("fecha_creacion", "")),
                "password_hash": str(record["password_hash"]),
            }
        self.users = loaded

    def stored_records(self) -> list[dict[str, str]]:
        return [dict(record) for record in self.users.values()]

    def remove_user(self, username: str) -> None:
        self.users.pop(username.strip().lower(), None)

    def public_user(self, username: str) -> dict[str, str]:
        account = self.users[username]
        full_name = " ".join(
            part for part in (
                account["nombre"],
                account["apellido_paterno"],
                account["apellido_materno"],
            ) if part
        )
        return {
            "id": account["id"],
            "name": full_name,
            "first_name": account["nombre"],
            "paternal_surname": account["apellido_paterno"],
            "maternal_surname": account["apellido_materno"],
            "email": account["correo"],
            "username": account["username"],
            "role": account["rol"],
            "created_at": account["fecha_creacion"],
        }

    def public_users(self) -> list[dict[str, str]]:
        return [self.public_user(username) for username in self.users]
