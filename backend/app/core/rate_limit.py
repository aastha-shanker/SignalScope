
from collections import deque
from dataclasses import dataclass
import ipaddress
import os
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


WINDOW_SECONDS = 60
DEFAULT_LIMITS = {
    "sentiment_predict": 10,
    "sentiment_analyze_article": 5,
    "analysis_article": 5,
}


def _positive_int(value: str | None, default: int) -> int:
    try:
        parsed = int(value) if value is not None else default
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default


def _trusted_proxy_ips() -> set[str]:
    
    configured = os.getenv("TRUSTED_PROXY_IPS", "")
    trusted = set()
    for value in configured.split(","):
        value = value.strip()
        if not value:
            continue
        try:
            trusted.add(str(ipaddress.ip_address(value)))
        except ValueError:
            # A malformed setting must not cause clients to trust headers.
            continue
    return trusted


def client_identity(request: Request) -> str:
    
    peer = request.client.host if request.client else "unknown"
    try:
        peer = str(ipaddress.ip_address(peer))
    except ValueError:
        # Test clients and unusual ASGI servers may use a non-IP peer name.
        pass

    if peer not in _trusted_proxy_ips():
        return peer

    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        return str(ipaddress.ip_address(forwarded))
    except ValueError:
        return peer


@dataclass(frozen=True)
class Limit:
    scope: str
    requests: int
    window_seconds: int


class InMemoryRateLimiter:
    def __init__(self):
        self._requests: dict[tuple[str, str], tuple[deque[float], int]] = {}
        self._lock = Lock()

    def _cleanup(self, now: float) -> None:
        
        for key, (timestamps, window_seconds) in list(self._requests.items()):
            if not timestamps or timestamps[-1] <= now - window_seconds:
                del self._requests[key]

    def allow(self, limit: Limit, client: str) -> bool:
        now = monotonic()
        cutoff = now - limit.window_seconds
        key = (limit.scope, client)
        with self._lock:
            self._cleanup(now)
            timestamps, _ = self._requests.get(key, (deque(), limit.window_seconds))
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= limit.requests:
                self._requests[key] = (timestamps, limit.window_seconds)
                return False
            timestamps.append(now)
            self._requests[key] = (timestamps, limit.window_seconds)
            return True

    def reset(self) -> None:
       
        with self._lock:
            self._requests.clear()


rate_limiter = InMemoryRateLimiter()


def configured_limit(scope: str) -> Limit:
    default = DEFAULT_LIMITS[scope]
    requests = _positive_int(os.getenv(f"RATE_LIMIT_{scope.upper()}_REQUESTS"), default)
    window = _positive_int(os.getenv("RATE_LIMIT_WINDOW_SECONDS"), WINDOW_SECONDS)
    return Limit(scope=scope, requests=requests, window_seconds=window)


def rate_limit(scope: str):
    
    def enforce(request: Request) -> None:
        limit = configured_limit(scope)
        if not rate_limiter.allow(limit, client_identity(request)):
            raise HTTPException(status_code=429, detail="Rate limit exceeded. Please try again later.", headers={"Retry-After": str(limit.window_seconds)})

    return enforce
