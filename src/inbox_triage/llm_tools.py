"""Wrappers around an LLM function: rate-limit throttling with retries, and a disk cache.

Copied from invoice-extractor for now. Technical debt: move both into ai-sprint-core
so every project shares one tested version.
"""

import hashlib
import threading
import time
from pathlib import Path
from typing import Callable

from ai_sprint_core.errors import TransientLLMError

LLMFn = Callable[[str], str]


class ThrottledLLM:
    """Spaces calls out to respect a rate limit and retries transient errors."""

    def __init__(self, llm: LLMFn, min_interval: float = 6.5, retries: int = 3, base_delay: float = 5.0,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> None:
        self.llm, self.min_interval, self.retries, self.base_delay = llm, min_interval, retries, base_delay
        self.sleep, self.clock = sleep, clock
        self._lock = threading.Lock()
        self._last_call = float("-inf")

    def __call__(self, prompt: str) -> str:
        for attempt in range(self.retries + 1):
            with self._lock:
                wait = self.min_interval - (self.clock() - self._last_call)
                if wait > 0:
                    self.sleep(wait)
                self._last_call = self.clock()
            try:
                return self.llm(prompt)
            except TransientLLMError:
                if attempt == self.retries:
                    raise
                self.sleep(self.base_delay * 2**attempt)
        raise AssertionError("unreachable")


class CachedLLM:
    """Stores each answer on disk, keyed by the model name and the full prompt.

    Change the prompt or the model and the key changes, so stale answers are never reused.
    """

    def __init__(self, llm: LLMFn, model: str, cache_dir: Path) -> None:
        self.llm, self.model, self.cache_dir = llm, model, cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.hits = self.misses = 0

    def __call__(self, prompt: str) -> str:
        key = hashlib.sha256(f"{self.model}\n{prompt}".encode()).hexdigest()[:20]
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            self.hits += 1
            return path.read_text(encoding="utf-8")
        self.misses += 1
        answer = self.llm(prompt)
        path.write_text(answer, encoding="utf-8")
        return answer


class RequestBudgetExceeded(Exception):
    """The run would go over its request budget, so it stopped before sending."""


class RequestBudget:
    """Counts real requests to the provider and refuses to send more than `limit`.

    Wrap the provider itself (inside the throttle), so every retry is counted too.
    """

    def __init__(self, llm: LLMFn, limit: int) -> None:
        self.llm, self.limit, self.used = llm, limit, 0

    def __call__(self, prompt: str) -> str:
        if self.used >= self.limit:
            raise RequestBudgetExceeded(f"request budget of {self.limit} used up")
        self.used += 1
        return self.llm(prompt)


class DailyRequestBudget:
    """Like RequestBudget, but the count starts again each UTC day. For the public demo.

    Groq's own limit is a rolling 24 hours, so set `limit` well below 100 to leave room.
    """

    def __init__(self, llm: LLMFn, limit: int, today: Callable[[], str] | None = None) -> None:
        self.llm, self.limit, self.used = llm, limit, 0
        self.today = today or (lambda: time.strftime("%Y-%m-%d", time.gmtime()))
        self._day = self.today()
        self._lock = threading.Lock()

    def __call__(self, prompt: str) -> str:
        with self._lock:
            if self.today() != self._day:
                self._day, self.used = self.today(), 0
            if self.used >= self.limit:
                raise RequestBudgetExceeded(f"daily demo budget of {self.limit} LLM requests used up")
            self.used += 1
        return self.llm(prompt)
