"""Per-provider concurrency and request-rate limiting for async API calls."""

from __future__ import annotations

import asyncio
import time


class AsyncRateLimiter:
    """Caps in-flight requests and spaces request starts to stay under a per-minute limit.

    asyncio primitives are bound to one event loop, so state is kept per running loop.
    """

    def __init__(self, max_concurrency: int, requests_per_minute: int | None = None):
        self.max_concurrency = max_concurrency
        self._interval = 60.0 / requests_per_minute if requests_per_minute else 0.0
        self._next_slot = 0.0
        self._per_loop: dict[int, tuple[asyncio.Semaphore, asyncio.Lock]] = {}

    def _primitives(self) -> tuple[asyncio.Semaphore, asyncio.Lock]:
        loop_id = id(asyncio.get_running_loop())
        if loop_id not in self._per_loop:
            self._per_loop[loop_id] = (asyncio.Semaphore(self.max_concurrency), asyncio.Lock())
        return self._per_loop[loop_id]

    async def __aenter__(self) -> AsyncRateLimiter:
        semaphore, slot_lock = self._primitives()
        await semaphore.acquire()
        if self._interval:
            async with slot_lock:
                now = time.monotonic()
                wait = self._next_slot - now
                self._next_slot = max(now, self._next_slot) + self._interval
            if wait > 0:
                await asyncio.sleep(wait)
        return self

    async def __aexit__(self, *exc: object) -> None:
        semaphore, _ = self._primitives()
        semaphore.release()
