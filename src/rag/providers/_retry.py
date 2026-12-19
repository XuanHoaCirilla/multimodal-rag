"""Retry policy shared by providers that call HTTP APIs directly."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}


def is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    status = getattr(exc, "code", None) or getattr(
        getattr(exc, "response", None), "status_code", None
    )
    return status in RETRYABLE_STATUS


async def with_retry[T](call: Callable[[], Awaitable[T]], attempts: int = 5) -> T:
    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(attempts),
        wait=wait_exponential_jitter(initial=1, max=60),
        retry=retry_if_exception(is_retryable),
        reraise=True,
    ):
        with attempt:
            return await call()
    raise AssertionError("unreachable")
