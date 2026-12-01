"""Authentication state actions delegated to the existing LoginManager."""

import logging

from authentication.register import RegisterDraft

log = logging.getLogger("app.account_state")


class AccountStateMixin:
    def sign_in(self, username: str, password: str) -> bool:
        success, user = self.login_manager.authenticate(username, password)
        self.current_user = user if success else None
        self.patients = []
        return success

    async def register(self, draft: RegisterDraft) -> tuple[bool, str | None]:
        success, message = self.login_manager.register(
            first_name=draft.first_name,
            paternal_surname=draft.paternal_name,
            maternal_surname=draft.maternal_name,
            username=draft.username,
            password=draft.password,
            email=draft.email,
            role=draft.role,
            admin_code=draft.admin_code,
        )
        if not success:
            return False, message
        try:
            await self._users_db.save_users(self.login_manager.stored_records())
        except Exception as error:
            log.exception("No se pudo persistir la cuenta registrada")
            self.login_manager.remove_user(draft.username)
            return False, f"No se pudo guardar la cuenta localmente: {error}"
        username = draft.username.strip().lower()
        self.users = self.login_manager.public_users()
        self.current_user = self.login_manager.public_user(username)
        self.patients = []
        return True, None

    def sign_out(self) -> None:
        # Stop the account-scoped MQTT session before the identity is cleared.
        self.close_mqtt()
        self.current_user = None
        self.patients = []
