"""Bound concurrent local FinBERT inference for the single-instance deployment."""

import os
from contextlib import contextmanager
from threading import BoundedSemaphore

from fastapi import HTTPException


def _positive_int(value: str | None, default: int) -> int:
    try:
        parsed = int(value) if value is not None else default
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default


class InferenceLimiter:
    def __init__(self, max_concurrency: int):
        self.max_concurrency = max_concurrency
        self._semaphore = BoundedSemaphore(max_concurrency)

    @contextmanager
    def permit(self):
        if not self._semaphore.acquire(blocking=False):
            raise HTTPException(status_code=503, detail="Analysis capacity is temporarily unavailable. Please try again shortly.")
        try:
            yield
        finally:
            self._semaphore.release()


INFERENCE_MAX_CONCURRENCY = _positive_int(os.getenv("INFERENCE_MAX_CONCURRENCY"), 2)
inference_limiter = InferenceLimiter(INFERENCE_MAX_CONCURRENCY)


def inference_capacity():
    """FastAPI dependency that releases the permit even if route code fails."""
    with inference_limiter.permit():
        yield
