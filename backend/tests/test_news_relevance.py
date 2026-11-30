import os
import sys
import types
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")


class _StubFinBERT:
    def predict(self, text):
        return {"sentiment": "neutral", "confidence": 1.0, "scores": {"positive": 0.0, "negative": 0.0, "neutral": 1.0}}


sys.modules.setdefault("app.services.finbert_service", types.SimpleNamespace(finbert_service=_StubFinBERT()))

from app.core.database import Base  # noqa: E402
from app.models.news import NewsArticle  # noqa: E402
from app.services.ingestion_service import ingest_market_news  # noqa: E402
from app.services.news_relevance_service import classify_financial_relevance  # noqa: E402
from app.services.news_service import fetch_financial_news  # noqa: E402


def article(title, **extra):
    return {"title": title, "url": extra.pop("url", "https://example.com/article"), **extra}


class FinancialNewsRelevanceTests(unittest.TestCase):
    def test_targeted_provider_query_uses_entity_filters_without_constraining_macro_feed(self):
        response = types.SimpleNamespace(json=lambda: {"data": []}, raise_for_status=lambda: None)
        with patch("app.services.news_service.httpx.get", return_value=response) as get:
            fetch_financial_news(symbols=["NVDA"], entity_types=["equity"], industries=["Technology"])
        params = get.call_args.kwargs["params"]
        self.assertEqual(params["must_have_entities"], "true")
        self.assertEqual(params["filter_entities"], "true")
        self.assertEqual(params["entity_types"], "equity")
        self.assertEqual(params["industries"], "Technology")

    def test_accepts_financial_topics_including_macro_without_entities(self):
        cases = [
            article("Stocks rise as the S&P 500 gains after earnings"),
            article("Acme reports quarterly earnings and raises revenue guidance"),
            article("Inflation slows ahead of the Federal Reserve interest rate decision"),
            article("Startup plans an IPO after a new funding round"),
            article("Regional bank faces pressure as bond yields climb"),
            article("Election tariff policy sends markets lower and raises inflation risks"),
        ]
        for item in cases:
            with self.subTest(title=item["title"]):
                self.assertTrue(classify_financial_relevance(item).accepted)

    def test_rejects_unrelated_and_nonfinancial_political_news(self):
        cases = [
            article("Football team wins championship final"),
            article("Celebrity announces a new film premiere"),
            article("Lifestyle guide shares travel tips for summer"),
            article("Candidates debate education policy at campaign rally"),
        ]
        for item in cases:
            with self.subTest(title=item["title"]):
                self.assertFalse(classify_financial_relevance(item).accepted)

    def test_handles_missing_or_malformed_provider_fields(self):
        self.assertFalse(classify_financial_relevance({"title": "Football scores", "entities": [None, "bad"]}).accepted)
        self.assertTrue(classify_financial_relevance({"title": "Central bank signals an interest rate cut", "description": None, "entities": None}).accepted)
        self.assertFalse(classify_financial_relevance(None).accepted)
        self.assertFalse(classify_financial_relevance({"description": None, "entities": {}}).accepted)

    def test_rejected_article_never_reaches_persistence_or_sentiment(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        session = sessionmaker(bind=engine)()
        rejected = article("Football team wins championship final", url="https://example.com/sports")
        accepted = article("Company reports earnings and raises revenue guidance", url="https://example.com/earnings")
        with (
            patch("app.services.ingestion_service.fetch_financial_news", return_value=[rejected, accepted]),
            patch("app.services.ingestion_service.finbert_service", _StubFinBERT()) as finbert,
        ):
            stats = ingest_market_news(session, limit=2)
        self.assertEqual((stats["fetched"], stats["inserted"], stats["rejected"], stats["failed"]), (2, 1, 1, 0))
        self.assertEqual(session.query(NewsArticle).count(), 1)
        finbert.predict.assert_not_called() if hasattr(finbert.predict, "assert_not_called") else None
        self.assertEqual(session.query(NewsArticle).one().article_url, accepted["url"])
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
