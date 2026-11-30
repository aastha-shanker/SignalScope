import os
import sys
import types
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")
os.environ["RATE_LIMIT_SENTIMENT_PREDICT_REQUESTS"] = "2"
os.environ["RATE_LIMIT_WINDOW_SECONDS"] = "60"


class _StubFinBERT:
    def predict(self, text):
        return {
            "sentiment": "positive",
            "confidence": 0.9,
            "scores": {"positive": 0.9, "negative": 0.05, "neutral": 0.05},
        }


sys.modules.setdefault(
    "app.services.finbert_service",
    types.SimpleNamespace(finbert_service=_StubFinBERT()),
)

from app.core.rate_limit import InMemoryRateLimiter, Limit, configured_limit, rate_limiter  # noqa: E402
from app.core.inference_limit import InferenceLimiter  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.core.dependencies import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.news import NewsArticle  # noqa: E402
from app.models.sentiment import SentimentResult  # noqa: E402


class RateLimitTests(unittest.TestCase):
    def setUp(self):
        rate_limiter.reset()
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        test_session = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)

        def override_get_db():
            db = test_session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        rate_limiter.reset()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def _predict(self, headers=None):
        return self.client.post("/api/sentiment/predict", json={"text": "Revenue rose."}, headers=headers)

    def test_requests_below_limit_succeed_and_excess_is_rejected(self):
        self.assertEqual(self._predict().status_code, 200)
        self.assertEqual(self._predict().status_code, 200)
        limited = self._predict()
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["retry-after"], "60")

    def test_limits_are_isolated_between_clients(self):
        first_client = TestClient(app, client=("198.51.100.1", 50000))
        second_client = TestClient(app, client=("198.51.100.2", 50000))
        for client in (first_client, second_client):
            response = client.post("/api/sentiment/predict", json={"text": "Revenue rose."})
            self.assertEqual(response.status_code, 200)

        self.assertEqual(first_client.post("/api/sentiment/predict", json={"text": "Revenue rose."}).status_code, 200)
        self.assertEqual(first_client.post("/api/sentiment/predict", json={"text": "Revenue rose."}).status_code, 429)

    def test_forwarded_headers_do_not_bypass_default_configuration(self):
        self.assertEqual(self._predict(headers={"X-Forwarded-For": "198.51.100.1"}).status_code, 200)
        self.assertEqual(self._predict(headers={"X-Forwarded-For": "198.51.100.2"}).status_code, 200)
        self.assertEqual(self._predict(headers={"X-Forwarded-For": "198.51.100.3"}).status_code, 429)

    def test_public_news_reads_are_not_rate_limited(self):
        for _ in range(4):
            self.assertEqual(self.client.get("/api/news").status_code, 200)

    def test_article_analysis_continues_to_work(self):
        response = self.client.post(
            "/api/analysis/article",
            json={"text": "Revenue rose 12% after the company improved annual guidance."},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("overall", response.json())

    def test_other_expensive_endpoints_are_limited(self):
        with patch.dict(
            os.environ,
            {
                "RATE_LIMIT_SENTIMENT_ANALYZE_ARTICLE_REQUESTS": "1",
                "RATE_LIMIT_ANALYSIS_ARTICLE_REQUESTS": "1",
            },
        ):
            article = {
                "headline": "Revenue rises on stronger demand",
                "source": "Test Wire",
                "article_url": "https://example.com/rate-limit-test",
            }
            self.assertEqual(self.client.post("/api/sentiment/analyze-article", json=article).status_code, 200)
            self.assertEqual(self.client.post("/api/sentiment/analyze-article", json=article).status_code, 429)

            analysis = {"text": "Revenue rose 12% after the company improved annual guidance."}
            self.assertEqual(self.client.post("/api/analysis/article", json=analysis).status_code, 200)
            self.assertEqual(self.client.post("/api/analysis/article", json=analysis).status_code, 429)

    def test_public_article_analysis_never_persists_submission(self):
        article = {
            "headline": "Revenue rises on stronger demand",
            "source": "Public Test Wire",
            "article_url": "https://example.com/public-submission",
        }
        response = self.client.post("/api/sentiment/analyze-article", json=article)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["article_id"])
        with self.engine.connect() as connection:
            self.assertEqual(connection.execute(NewsArticle.__table__.select()).fetchall(), [])
            self.assertEqual(connection.execute(SentimentResult.__table__.select()).fetchall(), [])

    def test_rate_limiter_removes_expired_client_buckets(self):
        limiter = InMemoryRateLimiter()
        limit = Limit(scope="test", requests=1, window_seconds=1)
        with patch("app.core.rate_limit.monotonic", side_effect=(100.0, 102.0)):
            self.assertTrue(limiter.allow(limit, "first"))
            self.assertTrue(limiter.allow(limit, "second"))
        self.assertEqual(set(limiter._requests), {("test", "second")})

    def test_inference_capacity_is_bounded_and_releases_after_failure(self):
        limiter = InferenceLimiter(1)
        held = limiter.permit()
        held.__enter__()
        with self.assertRaises(HTTPException) as busy:
            with limiter.permit():
                pass
        self.assertEqual(busy.exception.status_code, 503)
        held.__exit__(None, None, None)

        with self.assertRaises(RuntimeError):
            with limiter.permit():
                raise RuntimeError("model failure")
        with limiter.permit():
            pass

    def test_invalid_configuration_uses_safe_defaults(self):
        with patch.dict(
            os.environ,
            {"RATE_LIMIT_SENTIMENT_PREDICT_REQUESTS": "invalid", "RATE_LIMIT_WINDOW_SECONDS": "0"},
        ):
            limit = configured_limit("sentiment_predict")
        self.assertEqual(limit.requests, 10)
        self.assertEqual(limit.window_seconds, 60)

