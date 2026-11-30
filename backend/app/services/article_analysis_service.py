import math
import re

from app.services.finbert_service import finbert_service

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
    overall = normalized_sentiment(finbert_service.predict(text[:12000]))
    sentence_results = [{"text": item, **normalized_sentiment(finbert_service.predict(item))} for item in items]
    entities = _mentioned_entities(items)
    ranked = _rank(items, entities)
    primary, primary_entities = ranked[0]
    takeaways = [_attributed(item, names, entities) for item, names in ranked[1:6]]
    if not takeaways and len(ranked) == 1:
        takeaways = [_attributed(primary, primary_entities, entities)]
    metrics = [{"value": value.strip(), "context": item} for item in items for value in NUMBER_PATTERN.findall(item)]
    limitations = ["Summary is extractive: it selects source sentences rather than generating unsupported facts.", "Sentiment is FinBERT model output, not a price forecast or verified accuracy.", "Only figures explicitly present in the submitted text are shown."]
    if headline_only:
        limitations.insert(0, "This is headline-only analysis because no stored article body is available.")
    return {"title": title, "summary": " ".join(takeaways[:4]) or primary, "what_happened": _attributed(primary, primary_entities, entities), "why_it_matters": _why_it_matters(primary), "takeaways": takeaways, "overall": overall, "sentences": sentence_results, "metrics": metrics[:12], "entities": entities, "chart": [{"name": "Positive", "value": overall["scores"]["positive"], "color": "#22C55E"}, {"name": "Negative", "value": overall["scores"]["negative"], "color": "#F87171"}, {"name": "Neutral", "value": overall["scores"]["neutral"], "color": "#64748B"}], "positive_factors": [result["text"] for result in sentence_results if result["sentiment"] == "positive"][:3], "risks": [result["text"] for result in sentence_results if result["sentiment"] == "negative"][:3], "limitations": limitations}
