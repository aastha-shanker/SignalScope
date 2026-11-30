import importlib
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")


class _StubFinBERT:
    def predict(self, text):
        return {"sentiment": "neutral", "confidence": 1.0, "scores": {"positive": 0.0, "negative": 0.0, "neutral": 1.0}}


sys.modules.setdefault("app.services.finbert_service", types.SimpleNamespace(finbert_service=_StubFinBERT()))

from app.services import news_service, scheduler_service  # noqa: E402


class ProductionHardeningTests(unittest.TestCase):
    def test_marketaux_errors_do_not_log_token_or_request_url(self):
        token = "mocked-secret-token"
        request = httpx.Request("GET", f"https://api.marketaux.com/v1/news/all?api_token={token}")
        response = httpx.Response(401, request=request)
        failure = httpx.HTTPStatusError("bad request", request=request, response=response)
        with (
            patch.object(news_service.settings, "MARKETAUX_API_TOKEN", token),
            patch("app.services.news_service.httpx.get", side_effect=failure),
            patch.object(news_service.logger, "warning") as log_warning,
            self.assertRaises(news_service.MarketauxRequestError),
        ):
            news_service.fetch_financial_news()
        rendered = repr(log_warning.call_args)
        self.assertNotIn(token, rendered)
        self.assertNotIn("api_token", rendered)

    def test_scheduler_logs_only_error_category(self):
        token = "mocked-secret-token"
        with (
            patch.object(scheduler_service, "SessionLocal", return_value=MagicMock()),
            patch.object(scheduler_service, "ingest_market_news", side_effect=RuntimeError(token)),
            patch.object(scheduler_service.logger, "error") as log_error,
        ):
            scheduler_service.scheduled_news_ingestion()
        self.assertNotIn(token, repr(log_error.call_args))

    def test_production_disables_docs_and_database_probe_by_default(self):
        import app.main as main
        with patch.dict(os.environ, {"APP_ENV": "production", "ENABLE_PRODUCTION_DOCS": "false"}, clear=False):
            production_main = importlib.reload(main)
            client = TestClient(production_main.app)
            self.assertEqual(client.get("/docs").status_code, 404)
            self.assertEqual(client.get("/redoc").status_code, 404)
            self.assertEqual(client.get("/openapi.json").status_code, 404)
            self.assertEqual(client.get("/api/db-health").status_code, 404)
        with patch.dict(os.environ, {"APP_ENV": "development"}, clear=False):
            importlib.reload(main)
