

from concurrent.futures import ThreadPoolExecutor  # noqa: F401 - kept only if needed; sequential below avoids Gradio queue errors
import json
import logging
import math
import os
import re
import time

import httpx

logger = logging.getLogger(__name__)

_VALID_LABELS = frozenset({"positive", "negative", "neutral"})
_MAX_CHARS = 1800  
_TIMEOUT = 45.0
_COLD_START_RETRIES = 1
_COLD_START_DELAY_SECONDS = 2.0


class FinBERTServiceError(RuntimeError):
    

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


def _safe_error_body(response: httpx.Response | None) -> str:
    if response is None:
        return ""
    try:
        text = response.text or ""
    except Exception:
        return ""
    return " ".join(text.split())[:300]


def _normalize_space_url(raw_url: str) -> str:
    url = raw_url.strip().rstrip("/")
    if not url:
        return ""
    
    slash_match = re.match(r"^(https?://)([^/]+)/([^/]+\.hf\.space)$", url, re.IGNORECASE)
    if slash_match:
        scheme, owner, space_host = slash_match.groups()
        return f"{scheme}{owner.lower()}-{space_host.lower()}"
    # Convert hub URL https://huggingface.co/spaces/Owner/space -> https://owner-space.hf.space
    hub_match = re.match(r"^https?://huggingface\.co/spaces/([^/]+)/([^/]+)$", url, re.IGNORECASE)
    if hub_match:
        owner, space = hub_match.groups()
        return f"https://{owner.lower()}-{space.lower()}.hf.space"
    return url


class FinBERTService:
    

    def __init__(self) -> None:
        
        self._token: str | None = None

    

    @staticmethod
    def _get_api_url() -> str:
        url = os.getenv("FINBERT_API_URL", "").strip()
        if not url:
            try:
                from app.core.database import settings
                url = (settings.FINBERT_API_URL or "").strip()
            except Exception:
                url = ""
        normalized = _normalize_space_url(url)
        if not normalized:
            logger.error("FINBERT_API_URL is not configured for FinBERT inference")
            raise FinBERTServiceError(
                "Sentiment inference service is not configured (FINBERT_API_URL missing).",
                status_code=503,
            )
        return normalized

    @staticmethod
    def _get_optional_token() -> str:
        token = os.getenv("HF_TOKEN", "").strip()
        if not token:
            try:
                from app.core.database import settings
                token = (settings.HF_TOKEN or "").strip()
            except Exception:
                token = ""
        return token

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        token = self._get_optional_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    @staticmethod
    def _validate_scores(raw_scores: dict) -> dict:
        scores: dict[str, float] = {}
        for label, raw_score in raw_scores.items():
            norm_label = str(label).strip().lower()
            if norm_label in _VALID_LABELS:
                if (
                    isinstance(raw_score, bool)
                    or not isinstance(raw_score, (int, float))
                    or not math.isfinite(raw_score)
                    or raw_score < 0.0
                ):
                    raise FinBERTServiceError(
                        "Invalid sentiment score returned by remote inference service.",
                        status_code=502,
                    )
                scores[norm_label] = round(float(raw_score), 4)

        if set(scores.keys()) != _VALID_LABELS:
            raise FinBERTServiceError(
                "Incomplete sentiment scores returned by remote inference service.",
                status_code=502,
            )

        predicted = max(scores, key=scores.get)  # type: ignore[arg-type]
        return {
            "sentiment": predicted,
            "confidence": scores[predicted],
            "scores": scores,
        }

    @classmethod
    def _parse_one(cls, raw: object) -> dict:
        
        if isinstance(raw, dict):
            if isinstance(raw.get("scores"), dict):
                return cls._validate_scores(raw["scores"])
            if all(label in {str(k).strip().lower() for k in raw.keys()} for label in _VALID_LABELS):
                return cls._validate_scores(raw)

        if isinstance(raw, list) and raw:
            raw_scores: dict[str, object] = {}
            for item in raw:
                if not isinstance(item, dict):
                    raise FinBERTServiceError(
                        "Malformed sentiment item from remote inference service.",
                        status_code=502,
                    )
                label = str(item.get("label", "")).strip().lower()
                if label in _VALID_LABELS:
                    raw_scores[label] = item.get("score")
            return cls._validate_scores(raw_scores)

        raise FinBERTServiceError(
            "Malformed sentiment response from remote inference service.",
            status_code=502,
        )

    @staticmethod
    def _parse_gradio_sse(body: str) -> object:
        """Extract the final JSON payload from a Gradio /gradio_api/call/<fn>/<event_id> SSE response."""
        current_event = None
        last_complete_data = None

        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("event:"):
                current_event = line[len("event:"):].strip().lower()
                if current_event == "error":
                    raise FinBERTServiceError(
                        "Gradio Space returned an inference error.",
                        status_code=502,
                    )
            elif line.startswith("data:") and current_event == "complete":
                last_complete_data = line[len("data:"):].strip()

        if last_complete_data is None:
            raise FinBERTServiceError(
                "Incomplete SSE response from Gradio Space.",
                status_code=502,
            )

        try:
            parsed = json.loads(last_complete_data)
        except ValueError as exc:
            raise FinBERTServiceError(
                "Invalid JSON in Gradio Space SSE response.",
                status_code=502,
            ) from exc

        if isinstance(parsed, list) and parsed:
            return parsed[0]
        raise FinBERTServiceError(
            "Unexpected Gradio SSE data payload.",
            status_code=502,
        )

    def _request_with_retry(self, method: str, url: str, *, json_payload: dict | None = None, timeout: float = _TIMEOUT) -> httpx.Response:
        headers = self._headers()
        last_error: FinBERTServiceError | None = None

        for attempt in range(_COLD_START_RETRIES + 1):
            try:
                if method == "POST":
                    response = httpx.post(url, headers=headers, json=json_payload, timeout=timeout)
                else:
                    response = httpx.get(url, headers=headers, timeout=timeout)
                response.raise_for_status()
                return response
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                body = _safe_error_body(exc.response)
                logger.error(
                    "Remote FinBERT API error | status=%s | attempt=%s | body=%s",
                    status,
                    attempt + 1,
                    body,
                )
                if status == 503:
                    last_error = FinBERTServiceError(
                        "FinBERT Space is waking up or loading. Please retry shortly.",
                        status_code=503,
                    )
                    if attempt < _COLD_START_RETRIES:
                        time.sleep(_COLD_START_DELAY_SECONDS)
                        continue
                    raise last_error from None
                if status in (401, 403):
                    raise FinBERTServiceError(
                        "Remote FinBERT authentication failed. Check HF_TOKEN permissions.",
                        status_code=502,
                    ) from None
                if status == 429:
                    raise FinBERTServiceError(
                        "Remote FinBERT API rate limit exceeded. Please retry shortly.",
                        status_code=429,
                    ) from None
                raise FinBERTServiceError(
                    f"Remote FinBERT API failed with status {status}.",
                    status_code=502,
                ) from None
            except httpx.TimeoutException:
                logger.error(
                    "Remote FinBERT API request timed out (timeout=%ss, attempt=%s)",
                    timeout,
                    attempt + 1,
                )
                last_error = FinBERTServiceError(
                    "Remote FinBERT API timed out.",
                    status_code=504,
                )
                if attempt < _COLD_START_RETRIES:
                    time.sleep(_COLD_START_DELAY_SECONDS)
                    continue
                raise last_error from None
            except httpx.HTTPError as exc:
                logger.error("Remote FinBERT connection error (%s)", type(exc).__name__)
                raise FinBERTServiceError(
                    "Unable to reach remote FinBERT inference service.",
                    status_code=502,
                ) from None

        if last_error is not None:
            raise last_error
        raise FinBERTServiceError("Remote FinBERT inference failed.", status_code=502)

    #

    def predict(self, sentence: str) -> dict:
        
        if not sentence or not sentence.strip():
            raise ValueError("Input sentence cannot be empty.")

        text = sentence.strip()[:_MAX_CHARS]
        base_url = self._get_api_url()

        call_url = f"{base_url}/gradio_api/call/predict"
        step1 = self._request_with_retry("POST", call_url, json_payload={"data": [text]}, timeout=_TIMEOUT)
        try:
            event_id = step1.json()["event_id"]
        except (ValueError, KeyError, TypeError):
            logger.error("Gradio call did not return event_id | body=%s", _safe_error_body(step1))
            raise FinBERTServiceError(
                "Invalid response from Gradio Space (missing event_id).",
                status_code=502,
            ) from None

        result_url = f"{base_url}/gradio_api/call/predict/{event_id}"
        step2 = self._request_with_retry("GET", result_url, timeout=_TIMEOUT)
        payload = self._parse_gradio_sse(step2.text)
        return self._parse_one(payload)

    def predict_batch(self, texts: list[str]) -> list[dict]:
        
        if not texts:
            return []

        if any(not t or not t.strip() for t in texts):
            raise ValueError("Input texts cannot contain empty strings.")

        return [self.predict(t.strip()[:_MAX_CHARS]) for t in texts]


# Shared instance — lightweight, no network call at import time.
finbert_service = FinBERTService()
