"""Async orchestration for spectral windows, kept outside observable AppState."""

import asyncio
from collections.abc import Callable

from signal_processing.spectral_service import SpectralAnalysisService


class SpectralRuntime:
    """Run one cooperative DFT at a time and coalesce stale UI windows."""

    def __init__(self, sample_rate_hz: int = 250):
        self.service = SpectralAnalysisService(sample_rate_hz)
        self.generation = 0
        self._pending: dict | None = None
        self._task: asyncio.Task | None = None

    def reset(self) -> None:
        self.generation += 1
        self._pending = None

    def submit(
        self,
        samples: tuple[int, ...],
        *,
        window_start_index: int,
        qrs_indices: tuple[int, ...],
        session_id: int | None,
        is_current: Callable[[int, int | None], bool],
        on_result: Callable[[dict], None],
        on_error: Callable[[Exception], None],
    ) -> None:
        loop = asyncio.get_running_loop()
        self._pending = {
            "generation": self.generation,
            "session_id": session_id,
            "samples": tuple(samples),
            "start": window_start_index,
            "qrs_indices": tuple(qrs_indices),
            "is_current": is_current,
            "on_result": on_result,
            "on_error": on_error,
        }
        if self._task is None or self._task.done():
            self._task = loop.create_task(self._drain())

    async def _drain(self) -> None:
        while self._pending is not None:
            item = self._pending
            self._pending = None
            try:
                result = await self.service.analyze_window(
                    item["samples"],
                    window_start_index=item["start"],
                    qrs_indices=item["qrs_indices"],
                )
            except Exception as error:
                if item["is_current"](item["generation"], item["session_id"]):
                    item["on_error"](error)
                continue
            if item["is_current"](item["generation"], item["session_id"]):
                item["on_result"](result)
        self._task = None
