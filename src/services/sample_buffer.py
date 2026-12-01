"""Small fixed-capacity chronological buffer used by the acquisition service."""


class CircularBuffer:
    """Fixed-size chronological ring buffer for the live graph window."""

    def __init__(self, capacity: int):
        if capacity < 1:
            raise ValueError("La capacidad del buffer debe ser positiva.")
        self.capacity = capacity
        self._items = [0.0] * capacity
        self._next = 0
        self._count = 0

    def append(self, value: float) -> None:
        self._items[self._next] = float(value)
        self._next = (self._next + 1) % self.capacity
        self._count = min(self._count + 1, self.capacity)

    def values(self, pad: bool = True) -> tuple[float, ...]:
        start = (self._next - self._count) % self.capacity
        ordered = tuple(
            self._items[(start + index) % self.capacity]
            for index in range(self._count)
        )
        if not pad or self._count == self.capacity:
            return ordered
        pad_value = ordered[0] if ordered else 0.0
        return (pad_value,) * (self.capacity - self._count) + ordered

    def clear(self) -> None:
        self._items = [0.0] * self.capacity
        self._next = 0
        self._count = 0
