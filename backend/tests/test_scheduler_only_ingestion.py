import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")


class _StubFinBERT:
    def predict(self, text):
        return {
            "sentiment": "positive",
            "confidence": 0.91,
            "scores": {"positive": 0.91, "negative": 0.04, "neutral": 0.05},
        }


# Avoid loading the transformer model during unit tests if not already stubbed.
sys.modules.setdefault(
    "app.services.finbert_service",
    types.SimpleNamespace(finbert_service=_StubFinBERT()),
)

from app.core.database import Base  # noqa: E402
from app.core.dependencies import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.news import NewsArticle, NewsArticleEntity  # noqa: E402
from app.models.sentiment import SentimentResult  # noqa: E402
from app.services import scheduler_service  # noqa: E402
from app.services.news_service import MARKETAUX_URL  # noqa: E402


def _mock_marketaux_response(articles):
    response = MagicMock()
    response.json.return_value = {"data": articles}
    response.raise_for_status.return_value = None
    return response


class SchedulerOnlyIngestionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.TestSessionLocal = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
        )

        def override_get_db():
            db = self.TestSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def _db_counts(self):
        with self.TestSessionLocal() as db:
            return (
                db.query(NewsArticle).count(),
                db.query(SentimentResult).count(),
                db.query(NewsArticleEntity).count(),
            )

    def test_public_and_alternative_ingest_requests_are_rejected_without_provider_or_db_writes(self):
        requests = [
            ("POST", "/api/news/ingest", {}),
            ("POST", "/api/news/ingest?symbols=NVDA&limit=5", {}),
            ("POST", "/api/news/ingest/", {}),
            ("POST", "/api/news/INGEST", {}),
            ("POST", "/api/news/ingest", {"headers": {"Authorization": "Bearer fake-token"}}),
            ("POST", "/api/news/ingest", {"headers": {"X-Scheduler-Secret": "fake-secret"}}),
            ("GET", "/api/news/ingest", {}),
            ("PUT", "/api/news/ingest", {}),
            ("PATCH", "/api/news/ingest", {}),
            ("DELETE", "/api/news/ingest", {}),
        ]

        with patch("app.services.news_service.httpx.get", side_effect=AssertionError("Marketaux must not be called")) as mock_get:
            for method, path, kwargs in requests:
                with self.subTest(method=method, path=path, headers=kwargs.get("headers")):
                    response = self.client.request(method, path, **kwargs)
                    self.assertEqual(response.status_code, 404)

            mock_get.assert_not_called()

        self.assertEqual(self._db_counts(), (0, 0, 0))

    def test_openapi_schema_does_not_expose_ingest_route(self):
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        paths = response.json().get("paths", {})
        self.assertNotIn("/api/news/ingest", paths)
        self.assertIn("/api/news", paths)

    def test_direct_scheduled_ingestion_succeeds_and_deduplicates_with_mocked_provider(self):
        mocked_articles = [
            {
                "title": "NVIDIA raises revenue guidance on strong data center demand",
                "source": "MarketWire",
                "url": "https://example.com/news/nvidia-guidance",
                "published_at": "2026-11-29T10:00:00Z",
                "entities": [{"symbol": "NVDA", "name": "NVIDIA"}],
            },
            {
                "title": "Microsoft raises revenue forecast as cloud growth boosts earnings",
                "source": "FinanceDaily",
                "url": "https://example.com/news/msft-cloud",
                "published_at": "2026-11-29T09:30:00Z",
                "entities": [{"symbol": "MSFT", "name": "Microsoft"}],
            },
        ]

        with (
            patch.object(scheduler_service, "SessionLocal", self.TestSessionLocal),
            patch("app.services.ingestion_service.finbert_service", _StubFinBERT()),
            patch("app.services.news_service.httpx.get", return_value=_mock_marketaux_response(mocked_articles)) as mock_get,
        ):
            scheduler_service.scheduled_news_ingestion()
            self.assertEqual(mock_get.call_count, 1)
            _, kwargs = mock_get.call_args
            self.assertEqual(mock_get.call_args.args[0], MARKETAUX_URL)
            self.assertEqual(kwargs["params"]["limit"], 10)
            self.assertEqual(kwargs["params"]["language"], "en")

            self.assertEqual(self._db_counts(), (2, 2, 2))

            # Second scheduled run with identical articles must deduplicate by article_url.
            scheduler_service.scheduled_news_ingestion()
            self.assertEqual(mock_get.call_count, 2)
            self.assertEqual(self._db_counts(), (2, 2, 2))

    def test_scheduler_registers_hourly_in_process_job(self):
        fake_scheduler = MagicMock()
        fake_scheduler.running = False
        fake_scheduler.get_job.return_value = types.SimpleNamespace(next_run_time="2026-11-29T12:00:00+00:00")

        with patch.object(scheduler_service, "scheduler", fake_scheduler):
            scheduler_service.start_scheduler()

        self.assertEqual(fake_scheduler.add_job.call_count, 2)
        initial_call, hourly_call = fake_scheduler.add_job.call_args_list
        self.assertEqual(initial_call.args[0], scheduler_service.scheduled_news_ingestion)
        self.assertEqual(initial_call.kwargs["trigger"], "date")
        self.assertEqual(initial_call.kwargs["id"], scheduler_service.INITIAL_JOB_ID)
        self.assertGreater(initial_call.kwargs["run_date"].timestamp(), 0)
        self.assertEqual(hourly_call.args[0], scheduler_service.scheduled_news_ingestion)
        self.assertEqual(hourly_call.kwargs, {
            "trigger": "interval",
            "hours": 1,
            "id": scheduler_service.HOURLY_JOB_ID,
            "name": "Hourly Global Financial News Ingestion",
            "replace_existing": True,
            "max_instances": 1,
            "coalesce": True,
        })
        fake_scheduler.start.assert_called_once()

    def test_scheduler_start_schedules_but_does_not_directly_run_initial_ingestion(self):
        fake_scheduler = MagicMock()
        fake_scheduler.running = False
        fake_scheduler.get_job.return_value = types.SimpleNamespace(next_run_time="later")
        with (
            patch.object(scheduler_service, "scheduler", fake_scheduler),
            patch.object(scheduler_service, "scheduled_news_ingestion") as ingest,
        ):
            scheduler_service.start_scheduler()
        ingest.assert_not_called()

    def test_failed_run_rolls_back_and_does_not_block_later_run(self):
        session = MagicMock()
        success = {"fetched": 1, "inserted": 1, "skipped": 0, "failed": 0}
        with (
            patch.object(scheduler_service, "SessionLocal", return_value=session),
            patch.object(scheduler_service, "ingest_market_news", side_effect=[RuntimeError("provider unavailable"), success]) as ingest,
        ):
            scheduler_service.scheduled_news_ingestion()
            scheduler_service.scheduled_news_ingestion()
        self.assertEqual(ingest.call_count, 2)
        session.rollback.assert_called_once()
        self.assertEqual(scheduler_service.ingestion_status()["last_result"], success)

    def test_public_dashboard_news_reading_endpoints_remain_functional(self):
        mocked_articles = [
            {
                "title": "NVIDIA beats quarterly earnings expectations",
                "source": "MarketWire",
                "url": "https://example.com/news/nvda-q4",
                "published_at": "2026-11-29T10:00:00Z",
                "entities": [{"symbol": "NVDA", "name": "NVIDIA"}],
            },
            {
                "title": "Apple raises revenue guidance after quarterly earnings",
                "source": "TechFinance",
                "url": "https://example.com/news/aapl-silicon",
                "published_at": "2026-11-29T08:00:00Z",
                "entities": [{"symbol": "AAPL", "name": "Apple"}],
            },
        ]

        with (
            patch.object(scheduler_service, "SessionLocal", self.TestSessionLocal),
            patch("app.services.ingestion_service.finbert_service", _StubFinBERT()),
            patch("app.services.news_service.httpx.get", return_value=_mock_marketaux_response(mocked_articles)),
        ):
            scheduler_service.scheduled_news_ingestion()

        with patch("app.services.news_service.httpx.get", side_effect=AssertionError("GET /api/news must not call Marketaux")):
            all_news = self.client.get("/api/news")
            self.assertEqual(all_news.status_code, 200)
            payload = all_news.json()
            self.assertEqual(payload["total"], 2)
            self.assertEqual(payload["count"], 2)
            self.assertEqual(len(payload["articles"]), 2)

            filtered_ticker = self.client.get("/api/news?ticker=NVDA")
            self.assertEqual(filtered_ticker.status_code, 200)
            self.assertEqual(filtered_ticker.json()["total"], 1)
            self.assertEqual(filtered_ticker.json()["articles"][0]["related_ticker"], "NVDA")

            filtered_sentiment = self.client.get("/api/news?sentiment=positive")
            self.assertEqual(filtered_sentiment.status_code, 200)
            self.assertEqual(filtered_sentiment.json()["total"], 2)

            invalid_sentiment = self.client.get("/api/news?sentiment=bullish")
            self.assertEqual(invalid_sentiment.status_code, 400)

            health = self.client.get("/api/health")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json()["status"], "healthy")

            status = self.client.get("/api/news/status")
            self.assertEqual(status.status_code, 200)
            self.assertIn("last_successful_ingestion_at", status.json())
            self.assertIn("next_scheduled_execution_at", status.json())

    def test_cron_ingest_requires_valid_cron_secret_and_fails_closed(self):
        with patch("app.services.news_service.httpx.get", side_effect=AssertionError("Marketaux must not be called")):
            
            env_without_cron = {k: v for k, v in os.environ.items() if k != "CRON_SECRET"}
            with patch.dict(os.environ, env_without_cron, clear=True):
                res = self.client.post("/api/cron/ingest", headers={"Authorization": "Bearer anything"})
                self.assertEqual(res.status_code, 401)

            # Invalid or missing header when CRON_SECRET is set
            with patch.dict(os.environ, {"CRON_SECRET": "cron-secret-123"}, clear=False):
                self.assertEqual(self.client.post("/api/cron/ingest").status_code, 401)
                self.assertEqual(
                    self.client.get("/api/cron/ingest", headers={"Authorization": "Bearer wrong"}).status_code,
                    401,
                )

        self.assertEqual(self._db_counts(), (0, 0, 0))

        mocked_articles = [
            {
                "title": "NVIDIA raises revenue guidance on strong data center demand",
                "source": "MarketWire",
                "url": "https://example.com/news/nvidia-cron",
                "published_at": "2026-11-29T10:00:00Z",
                "entities": [{"symbol": "NVDA", "name": "NVIDIA"}],
            }
        ]
        with (
            patch.dict(os.environ, {"CRON_SECRET": "cron-secret-123"}, clear=False),
            patch("app.services.ingestion_service.finbert_service", _StubFinBERT()),
            patch("app.services.news_service.httpx.get", return_value=_mock_marketaux_response(mocked_articles)),
        ):
            res = self.client.get("/api/cron/ingest", headers={"Authorization": "Bearer cron-secret-123"})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["inserted"], 1)
        self.assertEqual(self._db_counts(), (1, 1, 1))

    def test_ingestion_persists_articles_with_null_sentiment_when_finbert_fails(self):
        from app.services.ingestion_service import ingest_market_news

        existing_articles = [
            {
                "title": "Apple raises revenue guidance after quarterly earnings",
                "source": "TechFinance",
                "url": "https://example.com/news/existing-with-sentiment",
                "published_at": "2026-11-29T08:00:00Z",
                "entities": [{"symbol": "AAPL", "name": "Apple"}],
            }
        ]
        new_articles = [
            {
                "title": "NVIDIA beats quarterly earnings expectations",
                "source": "MarketWire",
                "url": "https://example.com/news/nvda-null-sentiment",
                "published_at": "2026-11-29T10:00:00Z",
                "entities": [{"symbol": "NVDA", "name": "NVIDIA"}],
            }
        ]

        # 1. Seed an existing article with sentiment
        with (
            patch("app.services.ingestion_service.finbert_service", _StubFinBERT()),
            patch("app.services.news_service.httpx.get", return_value=_mock_marketaux_response(existing_articles)),
            self.TestSessionLocal() as db,
        ):
            first_stats = ingest_market_news(db=db, limit=1)
        self.assertEqual(first_stats["saved"], 1)
        self.assertEqual(first_stats["analyzed"], 1)
        self.assertEqual(first_stats["pending_sentiment"], 0)
        self.assertEqual(self._db_counts(), (1, 1, 1))

        # 2. Ingest new article while FinBERT deliberately fails (e.g. HTTP 402)
        failing_finbert = MagicMock()
        failing_finbert.predict.side_effect = RuntimeError("Hugging Face Inference Providers credits exhausted.")
        with (
            patch("app.services.ingestion_service.finbert_service", failing_finbert),
            patch("app.services.news_service.httpx.get", return_value=_mock_marketaux_response(new_articles)),
            self.TestSessionLocal() as db,
        ):
            second_stats = ingest_market_news(db=db, limit=1)

        self.assertEqual(second_stats["fetched"], 1)
        self.assertEqual(second_stats["saved"], 1)
        self.assertEqual(second_stats["inserted"], 1)
        self.assertEqual(second_stats["analyzed"], 0)
        self.assertEqual(second_stats["pending_sentiment"], 1)
        self.assertEqual(second_stats["failed"], 0)

        # Article and entity saved; sentiment count unchanged (NULL for new article)
        self.assertEqual(self._db_counts(), (2, 1, 2))

        with self.TestSessionLocal() as db:
            saved_new = db.query(NewsArticle).filter(
                NewsArticle.article_url == "https://example.com/news/nvda-null-sentiment"
            ).first()
            saved_existing = db.query(NewsArticle).filter(
                NewsArticle.article_url == "https://example.com/news/existing-with-sentiment"
            ).first()
            self.assertIsNotNone(saved_new)
            self.assertIsNone(saved_new.sentiment)
            self.assertIsNotNone(saved_existing.sentiment)
            self.assertEqual(saved_existing.sentiment.sentiment_label, "positive")

        # GET /api/news returns both articles cleanly
        res = self.client.get("/api/news")
        self.assertEqual(res.status_code, 200)
        articles = res.json()["articles"]
        self.assertEqual(len(articles), 2)
        by_url = {item["article_url"]: item for item in articles}
        self.assertIsNone(by_url["https://example.com/news/nvda-null-sentiment"]["sentiment"])
        self.assertIsNone(by_url["https://example.com/news/nvda-null-sentiment"]["scores"])
        self.assertEqual(by_url["https://example.com/news/existing-with-sentiment"]["sentiment"], "positive")

    def test_scheduler_defaults_disabled_in_production_and_vercel(self):
        with patch.dict(os.environ, {"APP_ENV": "development"}, clear=True):
            self.assertTrue(scheduler_service._scheduler_default_enabled())
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            self.assertFalse(scheduler_service._scheduler_default_enabled())
        with patch.dict(os.environ, {"VERCEL": "1"}, clear=True):
            self.assertFalse(scheduler_service._scheduler_default_enabled())
        with patch.dict(os.environ, {"VERCEL": "1", "ENABLE_SCHEDULER": "true"}, clear=True):
            self.assertTrue(scheduler_service._scheduler_default_enabled())

    def test_cron_ingest_returns_409_when_in_process_lock_is_held(self):
        scheduler_service._ingestion_lock.acquire()
        try:
            with patch.dict(os.environ, {"CRON_SECRET": "cron-secret-123"}, clear=False):
                res = self.client.post("/api/cron/ingest", headers={"Authorization": "Bearer cron-secret-123"})
            self.assertEqual(res.status_code, 409)
        finally:
            scheduler_service._ingestion_lock.release()
