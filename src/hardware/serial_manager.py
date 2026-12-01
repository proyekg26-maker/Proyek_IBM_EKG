"""Guarded PySerial adapter for native desktop builds.

Flet Studio runs in a browser and cannot access the host computer's COM ports. The
web branch never imports PySerial; native desktop builds can enumerate and open ports.
"""

import asyncio
import importlib
import logging

log = logging.getLogger(f"app.{__name__}")


class SerialUnavailableError(RuntimeError):
    """Raised when physical serial access is unavailable on the current platform."""


class SerialManager:
    def __init__(self, web: bool = False, baudrate: int = 115200):
        self.web = web
        self.baudrate = baudrate
        self._connection = None
        self.active_port: str | None = None

    @staticmethod
    def _serial_modules():
        try:
            serial = importlib.import_module("serial")
            list_ports = importlib.import_module("serial.tools.list_ports")
        except ImportError as error:
            raise SerialUnavailableError(
                "PySerial no está instalado en esta compilación de escritorio."
            ) from error
        return serial, list_ports

    async def list_ports(self) -> list[str]:
        if self.web:
            return []
        _, list_ports = self._serial_modules()
        ports = await asyncio.to_thread(list_ports.comports)
        return sorted({str(port.device) for port in ports})

    async def connect(self, port: str) -> None:
        if self.web:
            raise SerialUnavailableError(
                "Los puertos COM físicos no están disponibles en Flet Studio/Web. "
                "Ejecuta la aplicación de escritorio o utiliza MODO DEMOSTRACIÓN."
            )
        serial, _ = self._serial_modules()
        await self.disconnect()
        connection = await asyncio.to_thread(
            serial.Serial,
            port=port,
            baudrate=self.baudrate,
            timeout=0.15,
        )
        self._connection = connection
        self.active_port = port
        log.info("Puerto serial abierto: %s", port)

    async def read_line(self) -> bytes:
        if self._connection is None:
            return b""
        return await asyncio.to_thread(self._connection.readline)

    async def disconnect(self) -> None:
        connection = self._connection
        self._connection = None
        self.active_port = None
        if connection is not None:
            try:
                await asyncio.to_thread(connection.close)
            except Exception:
                log.exception("No se pudo cerrar el puerto serial")
