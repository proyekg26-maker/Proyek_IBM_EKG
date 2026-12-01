"""Bounded event-loop queue used to keep MQTT work away from acquisition."""

import asyncio
from collections import deque
from dataclasses import dataclass


@dataclass
class QueuedPublish:
    topic: str
    payload: bytes
    qos: int
    retain: bool
    result: asyncio.Future


class BoundedDropQueue:
    """Single-event-loop FIFO that evicts the oldest stale batch at capacity."""

    def __init__(self, maxsize: int):
        if maxsize < 1:
            raise ValueError("maxsize debe ser positivo.")
        self.maxsize = maxsize
        self._items: deque[QueuedPublish] = deque()

    def put(self, item: QueuedPublish) -> QueuedPublish | None:
        evicted = self._items.popleft() if len(self._items) >= self.maxsize else None
        self._items.append(item)
        return evicted

    def get_nowait(self) -> QueuedPublish | None:
        return self._items.popleft() if self._items else None

    def __len__(self) -> int:
        return len(self._items)
