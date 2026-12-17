"""Bounded process-local TTL cache; no persistence or provider credentials."""

from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass
import time
from typing import Callable

from app.schemas.job_posting import JobCollectionResult

DEFAULT_TTL_SECONDS = 21600
DEFAULT_MAX_ENTRIES = 64


@dataclass
class _Entry:
    expires_at: float
    result: JobCollectionResult


class JobCache:
    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS,
                 max_entries: int = DEFAULT_MAX_ENTRIES,
                 clock: Callable[[], float] = time.monotonic):
        if ttl_seconds < 0 or max_entries < 1:
            raise ValueError("TTL must be nonnegative and capacity positive")
        self.ttl_seconds, self.max_entries, self._clock = ttl_seconds, max_entries, clock
        self._entries: OrderedDict[str, _Entry] = OrderedDict()

    def get(self, key: str) -> JobCollectionResult | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        if entry.expires_at <= self._clock():
            del self._entries[key]
            return None
        self._entries.move_to_end(key)
        result = deepcopy(entry.result)
        result.data_mode = "cached"
        return result

    def set(self, key: str, result: JobCollectionResult) -> None:
        self._entries.pop(key, None)
        self._entries[key] = _Entry(self._clock() + self.ttl_seconds, deepcopy(result))
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)
