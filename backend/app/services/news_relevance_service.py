

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


DEFAULT_RELEVANCE_THRESHOLD = 3

# These phrases describe the event itself, rather than merely a named company.
CATEGORY_TERMS = {
    "markets": (
        "stock market", "stocks", "equities", "share price", "index", "indices",
        "s&p 500", "nasdaq", "dow jones", "etf", "exchange traded fund", "mutual fund",
        "financial markets", "market rally", "market selloff", "trading session",
    ),
    "corporate_finance": (
        "earnings", "quarterly results", "financial results", "revenue", "profit", "net income",
        "operating income", "margin", "guidance", "forecast", "outlook", "dividend", "buyback",
    ),
    "deals": (
        "initial public offering", " ipo ", "ipo", "merger", "acquisition", "takeover",
        "fundraising", "funding round", "venture capital", "bankruptcy", "restructuring",
    ),
    "finance": (
        "bank", "banking", "lender", "financial institution", "bond", "treasury yield",
        "currency", "foreign exchange", "forex", "commodity", "oil prices", "gold prices",
        "cryptocurrency", "bitcoin", "ethereum", "stablecoin",
    ),
    "macro": (
        "inflation", "consumer price index", "cpi", "gdp", "gross domestic product",
        "interest rate", "rate cut", "rate hike", "central bank", "federal reserve", "fed ",
        "ecb", "monetary policy", "jobs report", "employment data", "unemployment rate",
        "payrolls", "economic growth", "recession",
    ),
    "market_policy": (
        "securities regulation", "financial regulation", "market regulation", "antitrust",
        "tariff", "trade policy", "sanctions", "capital controls", "debt ceiling",
    ),
}

UNRELATED_TERMS = (
    "celebrity", "movie", "film premiere", "album", "reality tv", "fashion", "recipe",
    "travel tips", "wedding", "horoscope", "football", "soccer", "cricket", "basketball",
    "baseball", "tennis", "murder", "shooting", "arrested", "missing person",
)

FINANCIAL_ENTITY_TYPES = {
    "equity", "stock", "index", "etf", "fund", "mutual fund", "bond", "currency",
    "crypto", "cryptocurrency", "commodity", "forex", "financial",
}
FINANCIAL_INDUSTRIES = {"financial", "banking", "investment", "insurance", "capital markets"}


@dataclass(frozen=True)
class RelevanceDecision:
    accepted: bool
    score: int
    categories: tuple[str, ...]


def _text(article: dict[str, Any]) -> str:
    return " ".join(
        str(article.get(field) or "")
        for field in ("title", "description", "snippet", "content", "keywords")
    ).lower()


def _contains(text: str, term: str) -> bool:
    return bool(re.search(r"(?<!\\w)" + re.escape(term.strip()) + r"(?!\\w)", text))


def classify_financial_relevance(article: object, threshold: int = DEFAULT_RELEVANCE_THRESHOLD) -> RelevanceDecision:
    """Return a safe, explainable decision for a Marketaux-shaped article."""
    if not isinstance(article, dict):
        return RelevanceDecision(False, 0, ())

    text = _text(article)
    if not text.strip():
        return RelevanceDecision(False, 0, ())

    categories = []
    score = 0
    for category, terms in CATEGORY_TERMS.items():
        if any(_contains(text, term) for term in terms):
            categories.append(category)
            score += 3

    # Entity type is corroboration only.  A raw company/person entity earns no
    # relevance points, preventing celebrity/product/general-company coverage.
    entities = article.get("entities")
    if isinstance(entities, list):
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            entity_type = str(entity.get("type") or entity.get("entity_type") or "").lower()
            industry = str(entity.get("industry") or "").lower()
            if entity_type in FINANCIAL_ENTITY_TYPES or industry in FINANCIAL_INDUSTRIES:
                score += 1
                categories.append("financial_entity")
                break

    # Ordinary political coverage needs an explicit financial/market signal.
    # A high-confidence market/macro/deal phrase wins over an incidental sports
    # or lifestyle word (for example a sponsor name).
    has_financial_signal = bool(categories and any(c != "financial_entity" for c in categories))
    if any(_contains(text, term) for term in UNRELATED_TERMS) and not has_financial_signal:
        return RelevanceDecision(False, score, tuple(categories))

    return RelevanceDecision(score >= threshold and has_financial_signal, score, tuple(categories))
