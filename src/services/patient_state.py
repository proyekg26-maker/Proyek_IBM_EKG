"""Patient-oriented AppState actions delegated to PatientService."""

from models import PatientDraft
from services.patient_service import filter_patients, validate_patient


class PatientStateMixin:
    def _current_owner_id(self) -> str:
        user = self.current_user
        if not user or not user.get("id"):
            raise PermissionError("Inicia sesión para acceder a las fichas.")
        return user["id"]

    async def load_current_user_patients(self) -> None:
        user = self.current_user
        owner_id = user.get("id") if user else None
        self.patients = await self._patient_service.list_patients(owner_id=owner_id or "")

    async def save_patient(self, draft: PatientDraft, editing_id: str | None = None) -> dict:
        patient = await self._patient_service.save_patient(
            draft, owner_id=self._current_owner_id(), editing_id=editing_id,
        )
        await self.load_current_user_patients()
        return patient

    async def delete_patient(self, patient_id: str) -> None:
        await self._patient_service.delete_patient(patient_id, owner_id=self._current_owner_id())
        await self.load_current_user_patients()

    async def search_patients(self, query: str) -> list[dict]:
        return await self._patient_service.search_patients(query, owner_id=self._current_owner_id())

    def filter_patients(self, query: str) -> list[dict]:
        return filter_patients(self.patients, query)

    def validate_patient(self, draft: PatientDraft, editing_id: str | None = None) -> dict[str, str]:
        return validate_patient(draft, self.patients, editing_id)
