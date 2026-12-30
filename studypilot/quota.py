"""Share the site owner's free AI allowance fairly between the visitors of a public site."""

from __future__ import annotations

import threading
import time
from collections import deque

from .errors import RateLimitedError
from .llm import LLM

HOUR = 3600


class HourlyQuota:
    """At most `per_visitor` requests an hour each, and `total` for everyone together.

    The total matters because a visitor can always open the site again as someone new.
    """

    def __init__(self, per_visitor: int, total: int):
        self.per_visitor, self.total = per_visitor, total
        self._recent: deque[tuple[float, str]] = deque()
        self._lock = threading.Lock()  # visitors run in different threads

    def take(self, visitor: str, now: float | None = None) -> None:
        """Count one request, or raise RateLimitedError when the hour's share is used up."""
        now = time.time() if now is None else now
        with self._lock:
            while self._recent and self._recent[0][0] <= now - HOUR:
                self._recent.popleft()
            mine = sum(name == visitor for _at, name in self._recent)
            if mine >= self.per_visitor or len(self._recent) >= self.total:
                raise RateLimitedError(
                    "This demo's shared AI allowance is used up for now. Paste your own free key "
                    "under “AI model” in the sidebar, or come back in an hour."
                )
            self._recent.append((now, visitor))


class SharedLLM:
    """An AI model that counts every request before sending it."""

    def __init__(self, llm: LLM, quota: HourlyQuota, visitor: str):
        self._llm, self._quota, self._visitor = llm, quota, visitor

    def chat(self, *args, **options) -> str:
        self._quota.take(self._visitor)
        return self._llm.chat(*args, **options)
