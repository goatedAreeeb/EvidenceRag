"""Bounded session-local reports. All reads enforce the original creation deadline."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from ..core import ValidationError


@dataclass(frozen=True)
class Entry:
    request: str
    expires: float
    raw: bytes


class Reports:
    def __init__(self, capacity: int = 64, lifetime: int = 900):
        if not 1 <= capacity <= 64 or not 1 <= lifetime <= 900:
            raise ValidationError("Invalid report limits.")
        self.capacity, self.lifetime = capacity, lifetime
        self._lock = Lock()
        self._items: OrderedDict[tuple[str, str], Entry] = OrderedDict()

    def _expire(self) -> None:
        now = monotonic()
        for key in [k for k, item in self._items.items() if item.expires <= now]:
            del self._items[key]

    def put(self, session: str, report: str, request: str, raw: bytes) -> None:
        key = (session, report)
        with self._lock:
            self._expire()
            self._items[key] = Entry(request, monotonic() + self.lifetime, raw)
            self._items.move_to_end(key)
            while len(self._items) > self.capacity:
                self._items.popitem(last=False)

    def get(self, session: str, report: str) -> bytes | None:
        with self._lock:
            self._expire()
            item = self._items.get((session, report))
            return item.raw if item else None

    def repeat(self, session: str, request: str) -> bytes | None:
        with self._lock:
            self._expire()
            key = next(
                (k for k, v in self._items.items() if k[0] == session and v.request == request),
                None,
            )
            if key is not None:
                self._items.move_to_end(key)
                return self._items[key].raw
            return None
