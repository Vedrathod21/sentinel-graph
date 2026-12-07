from __future__ import annotations
import hashlib, json, datetime as dt
from enum import IntEnum


class Sens(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    CONFIDENTIAL = 2
    RESTRICTED = 3


def canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


class Clock:
    """Deterministic clock so demo output and tests are reproducible."""
    def __init__(self, start="2026-12-02T09:00:00+00:00", step_s=3):
        self.t = dt.datetime.fromisoformat(start)
        self.step = dt.timedelta(seconds=step_s)

    def now(self) -> str:
        self.t += self.step
        return self.t.isoformat()
