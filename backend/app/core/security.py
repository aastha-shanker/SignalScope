

import os
from urllib.parse import urlparse


DEVELOPMENT_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


def _valid_origin(value: str, require_https: bool) -> str | None:
    candidate = value.strip()
    if not candidate or candidate == "*":
        return None
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if require_https and parsed.scheme != "https":
        return None
    if parsed.path not in {"", "/"} or parsed.params or parsed.query or parsed.fragment:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def configured_cors_origins() -> list[str]:
    
    production = os.getenv("APP_ENV", "development").strip().lower() in {"production", "prod"}
    configured = os.getenv("CORS_ALLOWED_ORIGINS", "")
    origins = [] if production else list(DEVELOPMENT_ORIGINS)
    for value in configured.split(","):
        origin = _valid_origin(value, require_https=production)
        if origin and origin not in origins:
            origins.append(origin)
    return origins


def hsts_enabled() -> bool:
    
    return os.getenv("HSTS_ENABLED", "false").strip().lower() == "true"


def production_mode() -> bool:
    return os.getenv("APP_ENV", "development").strip().lower() in {"production", "prod"}


def production_docs_enabled() -> bool:
    return os.getenv("ENABLE_PRODUCTION_DOCS", "false").strip().lower() == "true"
