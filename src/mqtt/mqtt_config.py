"""Secure runtime configuration for the EMQX Cloud MQTT transport.

Secrets are read only from the process environment. They are never loaded into
Flet controls, logged, or included in repr output.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping
from uuid import uuid4

DEFAULT_HOST = "db7b9211.ala.us-east-1.emqxsl.com"
DEFAULT_PORT = 8883
DEFAULT_WS_PORT = 8084
DEFAULT_USERNAME = "proyek_ecg_sabie"


class MQTTConfigurationError(ValueError):
    """Configuration is missing or incompatible with the current runtime."""


@dataclass(frozen=True)
class MQTTConfig:
    host: str
    port: int
    username: str
    password: str = field(repr=False)
    client_id: str
    ca_cert: str | None = None
    web_runtime: bool = False

    @property
    def protocol_label(self) -> str:
        return "MQTTS / TLS · TCP" if not self.web_runtime else "WSS · navegador no habilitado"

    @property
    def tls_enabled(self) -> bool:
        return True

    @classmethod
    def from_environment(
        cls,
        *,
        web_runtime: bool = False,
        environ: Mapping[str, str] | None = None,
    ) -> "MQTTConfig":
        values = os.environ if environ is None else environ
        host = values.get("MQTT_HOST", DEFAULT_HOST).strip()
        port_text = values.get("MQTT_PORT", str(DEFAULT_PORT)).strip()
        username = values.get("MQTT_USERNAME", DEFAULT_USERNAME).strip()
        password = values.get("MQTT_PASSWORD", "")
        ca_cert = values.get("MQTT_CA_CERT", "").strip() or None
        client_prefix = values.get("MQTT_CLIENT_ID", "proyek-ibm").strip() or "proyek-ibm"
        # Each app instance gets its own identifier, even when a shared prefix is configured.
        client_id = f"{client_prefix[:48]}-{uuid4().hex[:10]}"
        try:
            port = int(port_text)
        except ValueError as error:
            raise MQTTConfigurationError("MQTT_PORT debe ser un número entero.") from error
        return cls(
            host=host,
            port=port,
            username=username,
            password=password,
            client_id=client_id,
            ca_cert=ca_cert,
            web_runtime=web_runtime,
        )

    def validate(self) -> None:
        if self.web_runtime:
            raise MQTTConfigurationError(
                "MQTT no está habilitado en Flet Studio/Pyodide: no se usa TCP allí y "
                "este proyecto no dispone de un puente JavaScript seguro para WSS."
            )
        if not self.host or any(character.isspace() for character in self.host):
            raise MQTTConfigurationError("MQTT_HOST no es válido.")
        if not 1 <= self.port <= 65535:
            raise MQTTConfigurationError("MQTT_PORT debe estar entre 1 y 65535.")
        if not self.username:
            raise MQTTConfigurationError("Falta configurar MQTT_USERNAME.")
        if not self.password:
            raise MQTTConfigurationError(
                "Falta MQTT_PASSWORD. Configura la credencial MQTT en el entorno seguro del proceso."
            )
        if not self.client_id or len(self.client_id) > 64:
            raise MQTTConfigurationError("MQTT_CLIENT_ID no es válido.")
        if self.ca_cert and not Path(self.ca_cert).is_file():
            raise MQTTConfigurationError("La ruta MQTT_CA_CERT no existe o no es un archivo.")


def valid_environment_key(name: str) -> bool:
    """Small helper for tests/documentation; no values or secrets are exposed."""
    return bool(re.fullmatch(r"MQTT_[A-Z0-9_]+", name))
