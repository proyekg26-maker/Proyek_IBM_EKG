"""Patient-record repository backed by the app's JSON preferences store."""

from typing import Any

from database.json_store import JsonPreferencesStore


class PatientsDatabase:
    COLLECTION = "patients"

    def __init__(self, store: JsonPreferencesStore):
        self._store = store

    async def list_patients(self) -> list[dict[str, Any]]:
        return await self._store.read(self.COLLECTION)

    async def save_patients(self, patients: list[dict[str, Any]]) -> None:
        await self._store.write(self.COLLECTION, patients)
