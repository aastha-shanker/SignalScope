import re
import logging

import httpx

from app.core.database import settings
from app.core.market_config import DEFAULT_NEWS_LIMIT

MARKETAUX_URL = "https://api.marketaux.com/v1/news/all"
logger = logging.getLogger(__name__)


class MarketauxRequestError(RuntimeError):
    """Provider failure with safe diagnostic metadata only."""

    def __init__(self, status_code: int | None = None):
        self.status_code = status_code
        super().__init__("Marketaux request failed")


def fetch_financial_news(symbols=None, limit=DEFAULT_NEWS_LIMIT, entity_types=None, industries=None):
    params = {"api_token": settings.MARKETAUX_API_TOKEN, "language": "en", "limit": limit, "group_similar": "true"}
    if symbols:
        params["symbols"] = ",".join(symbols)
        
        params.update({"must_have_entities": "true", "filter_entities": "true"})
    if entity_types:
        params["entity_types"] = ",".join(entity_types)
    if industries:
        params["industries"] = ",".join(industries)
    try:
        response = httpx.get(MARKETAUX_URL, params=params, timeout=30.0)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        status_code = exc.response.status_code if getattr(exc, "response", None) is not None else None
        logger.warning("Marketaux request failed (status=%s, category=%s)", status_code or "unavailable", type(exc).__name__)
        raise MarketauxRequestError(status_code) from exc
    payload = response.json()
    articles = payload.get("data", []) if isinstance(payload, dict) else []
    return articles if isinstance(articles, list) else []


def _mentions(value: str, text: str) -> bool:
    return bool(value and re.search(rf"(?<!\w){re.escape(value)}(?!\w)", text, re.I))


def normalize_article(article: dict) -> dict:
    """Only associate entities supported by the article text, never provider order."""
    headline = article.get("title") or ""
    body = " ".join(str(article.get(key) or "") for key in ("description", "snippet", "content"))
    text = f"{headline} {body}"
    entities = []
    for raw in article.get("entities") or []:
        if not isinstance(raw, dict):
            continue
        ticker = str(raw.get("symbol") or raw.get("ticker") or "").strip().upper() or None
        name = str(raw.get("name") or raw.get("company") or "").strip() or None
        score = (3 if name and _mentions(name, text) else 0) + (2 if ticker and _mentions(ticker, text) else 0)
        if score:
            entities.append({"ticker": ticker, "name": name, "score": score})
    unique = {(entity["ticker"], entity["name"]): entity for entity in entities}
    entities = list(unique.values())
    high_score = max((entity["score"] for entity in entities), default=0)
    leaders = [entity for entity in entities if entity["score"] == high_score and entity["ticker"]]
    # If text gives equal support to multiple companies, retain them but do not invent a primary.
    related_ticker = leaders[0]["ticker"] if len(leaders) == 1 else None
    return {"headline": headline or None, "source": article.get("source"), "article_url": article.get("url"), "published_at": article.get("published_at"), "related_ticker": related_ticker, "entities": [{"ticker": entity["ticker"], "name": entity["name"]} for entity in entities]}
