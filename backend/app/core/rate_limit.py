"""Rate limiting for the shared AI key.

A published deployment offers one operator-funded key to everyone who visits.
Without a limit, a single enthusiastic visitor exhausts the day's quota and
every later review reports "quota reached" - so the limit exists to keep the
service usable for the next person, not to ration it meanly.

Limits apply only to the operator's key. A visitor using their own key spends
their own quota and is not limited here.

In-memory and per-process: correct for the single-worker deployment this
project targets, and the point at which it stops being correct (more than one
worker) is the same point at which the JSON repository stops being correct.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


@dataclass
class Decision:
    allowed: bool
    reason: str = ""
    retry_after_seconds: int = 0


@dataclass
class RateLimiter:
    """Sliding-window limiter: per-caller per hour, and a global daily cap."""

    per_hour_per_caller: int
    per_day_total: int
    _callers: dict[str, list[float]] = field(default_factory=dict)
    _global: list[float] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def check(self, caller: str, *, now: float | None = None) -> Decision:
        now = now if now is not None else time.time()
        hour, day = now - 3600, now - 86400

        with self._lock:
            self._global = [t for t in self._global if t > day]
            if len(self._global) >= self.per_day_total:
                return Decision(
                    False,
                    "The shared AI quota for today is used up. The design findings "
                    "below are unaffected. Add your own free API key in Settings to "
                    "get the written interpretation now.",
                    retry_after_seconds=int(self._global[0] + 86400 - now),
                )

            recent = [t for t in self._callers.get(caller, []) if t > hour]
            if len(recent) >= self.per_hour_per_caller:
                wait = int(recent[0] + 3600 - now)
                return Decision(
                    False,
                    f"You have used the shared AI review {self.per_hour_per_caller} times "
                    f"this hour. Try again in {max(1, wait // 60)} minute(s), or add your "
                    "own free API key in Settings. The design findings below are unaffected.",
                    retry_after_seconds=wait,
                )

            recent.append(now)
            self._callers[caller] = recent
            self._global.append(now)
            return Decision(True)

    def snapshot(self, *, now: float | None = None) -> dict:
        """Remaining allowance, for the capabilities endpoint."""
        now = now if now is not None else time.time()
        with self._lock:
            used_today = len([t for t in self._global if t > now - 86400])
        return {
            "per_hour_per_visitor": self.per_hour_per_caller,
            "shared_remaining_today": max(0, self.per_day_total - used_today),
        }
