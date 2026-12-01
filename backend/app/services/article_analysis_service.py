import logging
import math
import re

from app.services.finbert_service import finbert_service

logger = logging.getLogger(__name__)
_MAX_CHARS = 1800  
_MAX_CHUNKS = 4


def _chunk_text(text: str, max_chars: int = _MAX_CHARS, max_chunks: int = _MAX_CHUNKS) -> list[str]:
    """Split long text on whitespace boundaries into chunks within FinBERT's token budget."""
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [normalized]

    chunks: list[str] = []
    start = 0
    while start < len(normalized) and len(chunks) < max_chunks:
        end = min(start + max_chars, len(normalized))
        if end < len(normalized):
            split_at = normalized.rfind(" ", start, end)
            if split_at > start:
                end = split_at
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end + 1 if end < len(normalized) else end
    return chunks


def _aggregate_sentiment(results: list[dict], weights: list[int]) -> dict:
    
    totals = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
    total_weight = 0.0
    for result, weight in zip(results, weights):
        norm = normalized_sentiment(result)
        w = max(1, weight)
        for label in totals:
            totals[label] += norm["scores"][label] * w
        total_weight += w
    averaged = {label: round(totals[label] / total_weight, 4) for label in totals}
    return normalized_sentiment({"scores": averaged})

SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
NUMBER_PATTERN = re.compile(r"(?:[$€£]\s?[\d,.]+(?:\s?(?:bn|billion|m|million|k))?|\b\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?\s?(?:bn|billion|m|million)\b)", re.I)
FINANCIAL_TERMS = {"earnings", "revenue", "sales", "profit", "loss", "margin", "guidance", "forecast", "outlook", "acquisition", "merger", "deal", "funding", "debt", "shares", "stock", "market", "regulatory", "inflation", "interest rates", "growth", "dividend", "buyback"}
TICKERS = {"NVDA": "NVIDIA", "MSFT": "Microsoft", "AAPL": "Apple", "GOOGL": "Alphabet", "META": "Meta Platforms", "AMZN": "Amazon", "AMD": "Advanced Micro Devices", "AVGO": "Broadcom", "INTC": "Intel", "QCOM": "Qualcomm", "JPM": "JPMorgan Chase", "BAC": "Bank of America", "GS": "Goldman Sachs", "MS": "Morgan Stanley", "LLY": "Eli Lilly", "JNJ": "Johnson & Johnson", "PFE": "Pfizer", "ABBV": "AbbVie", "WMT": "Walmart", "COST": "Costco", "TSLA": "Tesla", "HD": "Home Depot", "XOM": "Exxon Mobil", "CVX": "Chevron", "CAT": "Caterpillar", "GE": "GE Aerospace"}


def sentences(text: str) -> list[str]:
    return [item.strip() for item in SENTENCE_PATTERN.split(re.sub(r"\s+", " ", text)) if len(item.strip()) >= 20][:30]


def normalized_sentiment(result: dict | None) -> dict:
    raw = (result or {}).get("scores") or {}
    scores = {key: raw.get(key, 0.0) for key in ("positive", "negative", "neutral")}
    scores = {key: value if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0 else 0.0 for key, value in scores.items()}
    total = sum(scores.values())
    scores = {"positive": 0.0, "negative": 0.0, "neutral": 1.0} if total <= 0 else {key: value / total for key, value in scores.items()}
    sentiment = max(scores, key=scores.get)
    return {"sentiment": sentiment, "confidence": scores[sentiment], "scores": scores}


def _mentioned_entities(items: list[str]) -> list[dict]:
    entities = []
    for ticker, name in TICKERS.items():
        matches = [item for item in items if re.search(rf"\b{re.escape(ticker)}\b", item, re.I) or name.lower() in item.lower()]
        if matches:
            entities.append({"name": name, "ticker": ticker, "context": matches[0]})
    return entities


def _entity_names(sentence: str, entities: list[dict]) -> list[str]:
    return [entity["name"] for entity in entities if entity["name"].lower() in sentence.lower() or re.search(rf"\b{re.escape(entity['ticker'])}\b", sentence, re.I)]


def _score(sentence: str, entities: list[dict]) -> int:
    lower = sentence.lower()
    return sum(term in lower for term in FINANCIAL_TERMS) * 3 + bool(NUMBER_PATTERN.search(sentence)) * 2 + bool(_entity_names(sentence, entities))


def _rank(items: list[str], entities: list[dict]) -> list[tuple[str, list[str]]]:
    selected, seen = [], []
    for item in sorted(items, key=lambda value: _score(value, entities), reverse=True):
        words = set(re.findall(r"[a-z0-9]+", item.lower()))
        if any(len(words & prior) / max(1, len(words | prior)) > .72 for prior in seen):
            continue
        seen.append(words)
        selected.append((item, _entity_names(item, entities)))
    return selected


def _attributed(sentence: str, names: list[str], entities: list[dict]) -> str:
    return f"{names[0]}: {sentence}" if len(names) == 1 and len(entities) > 1 else sentence


def _why_it_matters(sentence: str) -> str:
    lower = sentence.lower()
    if any(term in lower for term in ("earnings", "revenue", "sales", "profit", "loss", "margin", "guidance", "forecast", "outlook")):
        return "The reported operating or outlook information is financially relevant because it provides source-based context on performance or expectations. This is not investment advice."
    if any(term in lower for term in ("acquisition", "merger", "deal", "funding", "debt")):
        return "The reported transaction or financing development is financially relevant because it may change the company’s capital, ownership, or strategy. This is an interpretation of the reported development, not investment advice."
    if any(term in lower for term in ("inflation", "interest rates", "regulatory", "market")):
        return "The report describes a market, policy, or macroeconomic development that may provide context for financial conditions. The article does not establish a specific investment outcome."
    return "The submitted text does not provide enough financial context to explain broader implications without speculation."


def analyze_article(title: str, text: str, headline_only: bool = False) -> dict:
    items = sentences(text)
    if not items:
        raise ValueError("No analyzable sentences were found.")

    entities = _mentioned_entities(items)
    ranked = _rank(items, entities)
    primary, primary_entities = ranked[0]
    takeaways = [_attributed(item, names, entities) for item, names in ranked[1:6]]
    if not takeaways and len(ranked) == 1:
        takeaways = [_attributed(primary, primary_entities, entities)]
    metrics = [{"value": value.strip(), "context": item} for item in items for value in NUMBER_PATTERN.findall(item)]
    limitations = [
        "Summary is extractive: it selects source sentences rather than generating unsupported facts.",
        "Sentiment is FinBERT model output, not a price forecast or verified accuracy.",
        "Only figures explicitly present in the submitted text are shown.",
    ]
    if headline_only:
        limitations.insert(0, "This is headline-only analysis because no stored article body is available.")

    sentiment_available = True
    sentiment_error: str | None = None
    overall: dict | None = None
    sentence_results: list[dict] = []
    chart: list[dict] = []
    positive_factors: list[str] = []
    risks: list[str] = []

    try:
        chunks = _chunk_text(text)
        batch_texts = chunks + items
        if hasattr(finbert_service, "predict_batch"):
            batch_results = finbert_service.predict_batch(batch_texts)
        else:
            batch_results = [finbert_service.predict(item) for item in batch_texts]

        if len(batch_results) != len(batch_texts):
            raise RuntimeError("Sentiment prediction count mismatch.")

        chunk_results = batch_results[: len(chunks)]
        sentence_predictions = batch_results[len(chunks) :]
        overall = _aggregate_sentiment(chunk_results, [len(c) for c in chunks])
        sentence_results = [
            {"text": item, **normalized_sentiment(result)}
            for item, result in zip(items, sentence_predictions)
        ]
        chart = [
            {"name": "Positive", "value": overall["scores"]["positive"], "color": "#22C55E"},
            {"name": "Negative", "value": overall["scores"]["negative"], "color": "#F87171"},
            {"name": "Neutral", "value": overall["scores"]["neutral"], "color": "#64748B"},
        ]
        positive_factors = [result["text"] for result in sentence_results if result["sentiment"] == "positive"][:3]
        risks = [result["text"] for result in sentence_results if result["sentiment"] == "negative"][:3]
    except Exception as exc:
        sentiment_available = False
        sentiment_error = str(exc) or "Remote sentiment inference is currently unavailable."
        logger.warning(
            "Article sentiment inference unavailable; returning deterministic analysis only (category=%s): %s",
            type(exc).__name__,
            exc,
        )
        sentence_results = [
            {"text": item, "sentiment": None, "confidence": None, "scores": None}
            for item in items
        ]
        limitations.insert(
            0,
            "Sentiment analysis was unavailable for this request; summary, entities, and financial figures remain deterministic.",
        )

    return {
        "title": title,
        "summary": " ".join(takeaways[:4]) or primary,
        "what_happened": _attributed(primary, primary_entities, entities),
        "why_it_matters": _why_it_matters(primary),
        "takeaways": takeaways,
        "sentiment_available": sentiment_available,
        "sentiment_error": sentiment_error,
        "overall": overall,
        "sentences": sentence_results,
        "metrics": metrics[:12],
        "entities": entities,
        "chart": chart,
        "positive_factors": positive_factors,
        "risks": risks,
        "limitations": limitations,
    }
