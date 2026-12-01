import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx


def load_finbert_module():
    """Load an isolated copy of finbert_service without torch or transformers."""
    path = Path(__file__).resolve().parents[1] / "app" / "services" / "finbert_service.py"
    spec = importlib.util.spec_from_file_location("isolated_finbert_service", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {spec.name: module}):
        spec.loader.exec_module(module)
    return module


def _mock_httpx_response(payload=None, status_code: int = 200, *, json_error: bool = False, text: str = ""):
    response = MagicMock(spec=httpx.Response)
    response.status_code = status_code
    response.text = text
    if json_error:
        response.json.side_effect = ValueError("Expecting value")
    else:
        response.json.return_value = payload
    if status_code >= 400:
        request = httpx.Request("POST", "https://example-finbert.hf.space/gradio_api/call/predict")
        response.raise_for_status.side_effect = httpx.HTTPStatusError(
            f"HTTP {status_code}", request=request, response=response
        )
    else:
        response.raise_for_status.return_value = None
    return response


def _mock_gradio_sse(scores_payload, *, event: str = "complete"):
    body = f"event: {event}\ndata: {json.dumps([scores_payload])}\n\n"
    return _mock_httpx_response(text=body, status_code=200)


class FinBERTDeploymentTests(unittest.TestCase):
    def test_import_and_init_make_no_network_calls_or_ml_imports(self):
        with patch("httpx.post") as mock_post, patch("httpx.get") as mock_get:
            module = load_finbert_module()
            service = module.FinBERTService()
        mock_post.assert_not_called()
        mock_get.assert_not_called()
        self.assertIsNotNone(service)
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("transformers", sys.modules)

    def test_url_normalization_fixes_slash_and_hub_urls(self):
        module = load_finbert_module()
        self.assertEqual(
            module._normalize_space_url("https://Aastha1506/signalscope-finbert-api.hf.space/"),
            "https://aastha1506-signalscope-finbert-api.hf.space",
        )
        self.assertEqual(
            module._normalize_space_url("https://huggingface.co/spaces/Aastha1506/signalscope-finbert-api"),
            "https://aastha1506-signalscope-finbert-api.hf.space",
        )

    def test_predict_positive_negative_neutral_via_gradio_sse(self):
        module = load_finbert_module()
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        cases = [
            ("positive", {"positive": 0.948, "negative": 0.0276, "neutral": 0.0243}, 0.948),
            ("negative", {"positive": 0.05001, "negative": 0.84444, "neutral": 0.10555}, 0.8444),
            ("neutral", {"positive": 0.13, "negative": 0.10, "neutral": 0.77}, 0.77),
        ]
        for expected_label, scores_payload, expected_conf in cases:
            with self.subTest(expected_label=expected_label):
                with (
                    patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
                    patch("httpx.post", return_value=_mock_httpx_response({"event_id": "evt123"})) as mock_post,
                    patch("httpx.get", return_value=_mock_gradio_sse(scores_payload)) as mock_get,
                ):
                    result = module.FinBERTService().predict("Financial update.")
                self.assertEqual(result["sentiment"], expected_label)
                self.assertEqual(result["confidence"], expected_conf)
                self.assertEqual(set(result["scores"].keys()), {"positive", "negative", "neutral"})
                self.assertEqual(mock_post.call_args.args[0], f"{space_url}/gradio_api/call/predict")
                self.assertEqual(mock_post.call_args.kwargs["json"], {"data": ["Financial update."]})
                self.assertEqual(mock_get.call_args.args[0], f"{space_url}/gradio_api/call/predict/evt123")

    def test_incomplete_labels_or_non_finite_scores_do_not_fabricate_zeros(self):
        module = load_finbert_module()
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        bad_payloads = [
            {"negative": 0.85, "neutral": 0.15},
            {"positive": float("nan"), "negative": 0.2, "neutral": 0.8},
            {},
            "unexpected-string",
        ]
        for payload in bad_payloads:
            with self.subTest(payload=payload):
                with (
                    patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
                    patch("httpx.post", return_value=_mock_httpx_response({"event_id": "evt123"})),
                    patch("httpx.get", return_value=_mock_gradio_sse(payload)),
                ):
                    with self.assertRaises(module.FinBERTServiceError):
                        module.FinBERTService().predict("Markets rally.")

    def test_gradio_sse_error_event_and_invalid_json_raise_service_error(self):
        module = load_finbert_module()
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
            patch("httpx.post", return_value=_mock_httpx_response({"event_id": "evt123"})),
            patch("httpx.get", return_value=_mock_httpx_response(text="event: error\ndata: null\n\n")),
        ):
            with self.assertRaisesRegex(module.FinBERTServiceError, "inference error"):
                module.FinBERTService().predict("Markets rally.")

        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
            patch("httpx.post", return_value=_mock_httpx_response(json_error=True, text="<html>Bad Gateway</html>")),
        ):
            with self.assertRaisesRegex(module.FinBERTServiceError, "missing event_id"):
                module.FinBERTService().predict("Markets rally.")

    def test_predict_empty_input_raises_value_error(self):
        module = load_finbert_module()
        with self.assertRaises(ValueError):
            module.FinBERTService().predict("   ")

    def test_missing_finbert_api_url_fails_closed(self):
        module = load_finbert_module()
        env = {k: v for k, v in os.environ.items() if k != "FINBERT_API_URL"}
        fake_settings = MagicMock(HF_TOKEN="", FINBERT_API_URL="")
        with (
            patch.dict(os.environ, env, clear=True),
            patch("app.core.database.settings", fake_settings),
        ):
            with self.assertRaisesRegex(module.FinBERTServiceError, "FINBERT_API_URL missing") as ctx:
                module.FinBERTService().predict("Markets rally.")
            self.assertEqual(ctx.exception.status_code, 503)

    def test_http_errors_and_timeouts_do_not_leak_token(self):
        module = load_finbert_module()
        secret = "hf_super_secret_token_value"
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        for status, expected_msg, expected_http_status in (
            (401, "authentication failed", 502),
            (403, "authentication failed", 502),
            (429, "rate limit exceeded", 429),
            (503, "waking up or loading", 503),
            (500, "failed with status 500", 502),
        ):
            with self.subTest(status=status):
                with (
                    patch.dict(os.environ, {"FINBERT_API_URL": space_url, "HF_TOKEN": secret}, clear=False),
                    patch("time.sleep"),
                    patch("httpx.post", return_value=_mock_httpx_response({}, status_code=status, text="upstream err")),
                ):
                    with self.assertRaisesRegex(module.FinBERTServiceError, expected_msg) as ctx:
                        module.FinBERTService().predict("Markets rally.")
                    self.assertEqual(ctx.exception.status_code, expected_http_status)
                    self.assertNotIn(secret, str(ctx.exception))

        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url, "HF_TOKEN": secret}, clear=False),
            patch("time.sleep"),
            patch("httpx.post", side_effect=httpx.TimeoutException("timed out")),
        ):
            with self.assertRaisesRegex(module.FinBERTServiceError, "timed out") as ctx:
                module.FinBERTService().predict("Markets rally.")
            self.assertEqual(ctx.exception.status_code, 504)
            self.assertNotIn(secret, str(ctx.exception))

    def test_cold_start_503_then_200_recovers(self):
        module = load_finbert_module()
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        cold_then_warm = [
            _mock_httpx_response({"detail": "loading"}, status_code=503, text="loading"),
            _mock_httpx_response({"event_id": "evt_warm"}),
        ]
        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
            patch("time.sleep"),
            patch("httpx.post", side_effect=cold_then_warm) as mock_post,
            patch("httpx.get", return_value=_mock_gradio_sse({"positive": 0.94, "negative": 0.02, "neutral": 0.04})),
        ):
            result = module.FinBERTService().predict("Revenue beat expectations.")
        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(result["sentiment"], "positive")
        self.assertEqual(result["confidence"], 0.94)

    def test_predict_batch_preserves_order_and_rejects_empty_sentence(self):
        module = load_finbert_module()
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        with self.assertRaises(ValueError):
            module.FinBERTService().predict_batch(["Revenue surged.", "   ", "Margins fell."])

        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
            patch("httpx.post", side_effect=[
                _mock_httpx_response({"event_id": "e1"}),
                _mock_httpx_response({"event_id": "e2"}),
            ]),
            patch("httpx.get", side_effect=[
                _mock_gradio_sse({"positive": 0.9, "negative": 0.02, "neutral": 0.08}),
                _mock_gradio_sse({"positive": 0.05, "negative": 0.85, "neutral": 0.10}),
            ]),
        ):
            results = module.FinBERTService().predict_batch(["Revenue surged.", "Margins fell."])
        self.assertEqual([r["sentiment"] for r in results], ["positive", "negative"])

    def test_article_analysis_endpoint_resilience_with_gradio_mock(self):
        os.environ.setdefault("DATABASE_URL", "sqlite://")
        os.environ.setdefault("MARKETAUX_API_TOKEN", "test")
        from app.main import app
        from app.services import article_analysis_service

        module = load_finbert_module()
        service = module.FinBERTService()
        space_url = "https://aastha1506-signalscope-finbert-api.hf.space"
        article_text = (
            "NVIDIA reported quarterly revenue of $35 billion, beating analyst estimates by 12%. "
            "Management warned that regulatory export restrictions could pressure margins next quarter."
        )
        client = TestClient(app)

        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
            patch.object(article_analysis_service, "finbert_service", service),
            patch("httpx.post", side_effect=[
                _mock_httpx_response({"event_id": "e0"}),
                _mock_httpx_response({"event_id": "e1"}),
                _mock_httpx_response({"event_id": "e2"}),
            ]),
            patch("httpx.get", side_effect=[
                _mock_gradio_sse({"positive": 0.88, "negative": 0.03, "neutral": 0.09}),
                _mock_gradio_sse({"positive": 0.91, "negative": 0.03, "neutral": 0.06}),
                _mock_gradio_sse({"positive": 0.08, "negative": 0.72, "neutral": 0.20}),
            ]),
        ):
            res = client.post("/api/analysis/article", json={"text": article_text})

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["sentiment_available"])
        self.assertEqual(body["overall"]["sentiment"], "positive")
        self.assertEqual(len(body["sentences"]), 2)
        self.assertEqual(body["sentences"][0]["sentiment"], "positive")
        self.assertEqual(body["sentences"][1]["sentiment"], "negative")

        # When Gradio Space is unavailable (503), deterministic analysis still succeeds with 200
        with (
            patch.dict(os.environ, {"FINBERT_API_URL": space_url}, clear=False),
            patch("time.sleep"),
            patch.object(article_analysis_service, "finbert_service", service),
            patch("httpx.post", return_value=_mock_httpx_response({}, status_code=503)),
        ):
            resilient_res = client.post("/api/analysis/article", json={"text": article_text})
        self.assertEqual(resilient_res.status_code, 200)
        resilient_body = resilient_res.json()
        self.assertFalse(resilient_body["sentiment_available"])
        self.assertIsNone(resilient_body["overall"])
        self.assertEqual(resilient_body["chart"], [])
        self.assertTrue(len(resilient_body["summary"]) > 0)
        self.assertTrue(all(s["sentiment"] is None and s["scores"] is None for s in resilient_body["sentences"]))
