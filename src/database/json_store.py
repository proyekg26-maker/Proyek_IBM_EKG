"""JSON persistence over Flet SharedPreferences for Pyodide and local builds.

The repository-facing API is intentionally small so the storage implementation can
be replaced by SQLite without changing services or views.
"""

import json
import logging
from typing import Any

import flet as ft

log = logging.getLogger(f"app.{__name__}")

APP_PREFIX = "proyek_ibm."
SCHEMA_VERSION = 1


class JsonPreferencesStore:
    def __init__(self, preferences: ft.SharedPreferences):
        self._preferences = preferences

    async def initialize(self) -> None:
        version = await self._preferences.get(f"{APP_PREFIX}schema_version")
        if version is None:
            await self._preferences.set(f"{APP_PREFIX}schema_version", SCHEMA_VERSION)
            return
        version = int(version)
        if version < SCHEMA_VERSION:
            await self._migrate(version)

    async def read(self, collection: str) -> list[dict[str, Any]]:
        raw = await self._preferences.get(f"{APP_PREFIX}{collection}")
        if raw is None:
            return []
        if not isinstance(raw, str):
            raise ValueError(f"El contenido guardado de {collection} no es JSON de texto.")
        value = json.loads(raw)
        if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
            raise ValueError(f"La colección guardada {collection} tiene un formato inválido.")
        return value

    async def write(self, collection: str, records: list[dict[str, Any]]) -> None:
        serialized = json.dumps(records, ensure_ascii=False, separators=(",", ":"))
        saved = await self._preferences.set(f"{APP_PREFIX}{collection}", serialized)
        if not saved:
            raise OSError(f"No se pudo guardar la colección {collection}.")

    async def _migrate(self, from_version: int) -> None:
        log.info("Migrando datos locales desde esquema %s a %s", from_version, SCHEMA_VERSION)
        # Add sequential transformations here when the stored record shape changes.
        saved = await self._preferences.set(f"{APP_PREFIX}schema_version", SCHEMA_VERSION)
        if not saved:
            raise OSError("No se pudo actualizar la versión del almacenamiento local.")
