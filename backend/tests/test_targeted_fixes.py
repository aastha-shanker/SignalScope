import os
import sys
import types
import unittest
from unittest.mock import patch

from pydantic import ValidationError

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")


class FakeFinBERT:
    def predict(self, text):
        return {"sentiment": "negative", "confidence": .9, "scores": {"positive": .032, "negative": .904, "neutral": .064}}


# Avoid loading the downloaded transformer model in deterministic unit tests.
sys.modules["app.services.finbert_service"] = types.SimpleNamespace(finbert_service=FakeFinBERT())

from app.services.article_analysis_service import analyze_article, normalized_sentiment  # noqa: E402
from app.services.news_service import normalize_article  # noqa: E402
from app.api.analysis import article_analysis  # noqa: E402
from app.schemas.analysis import ArticleAnalysisRequest  # noqa: E402
from app.services.article_extraction_service import ExtractedArticle  # noqa: E402


class FakeArticleDatabase:
    def __init__(self, article):
        self.article = article

    def get(self, model, article_id):
        return self.article if article_id == 1 else None


class TargetedFixTests(unittest.TestCase):
    def test_chart_uses_full_article_probabilities_and_confidence(self):
        result = analyze_article("Report", "Revenue fell 10% and the company cut guidance. Demand remained weak.")
        scores = result["overall"]["scores"]
        self.assertEqual({item["name"].lower(): item["value"] for item in result["chart"]}, scores)
        self.assertAlmostEqual(sum(item["value"] for item in result["chart"]), 1.0)
        self.assertEqual(result["overall"]["confidence"], scores[result["overall"]["sentiment"]])

    def test_invalid_scores_are_safe(self):
        result = normalized_sentiment({"scores": {"positive": float("nan"), "negative": -1}})
        self.assertEqual(result["scores"], {"positive": 0.0, "negative": 0.0, "neutral": 1.0})

    def test_provider_order_does_not_make_nvidia_sandisk_primary(self):
        article = {"title": "SanDisk expands flash-memory production", "entities": [{"symbol": "NVDA", "name": "NVIDIA"}, {"symbol": "SNDK", "name": "SanDisk"}]}
        result = normalize_article(article)
        self.assertEqual(result["related_ticker"], "SNDK")
        self.assertEqual(result["entities"], [{"ticker": "SNDK", "name": "SanDisk"}])

    def test_ambiguous_and_macro_articles_have_no_primary_ticker(self):
        macro = normalize_article({"title": "Inflation slows as interest rates remain elevated", "entities": [{"symbol": "NVDA", "name": "NVIDIA"}]})
        alphabet = normalize_article({"title": "Alphabet reports results", "entities": [{"symbol": "GOOG", "name": "Alphabet"}, {"symbol": "GOOGL", "name": "Alphabet"}]})
        self.assertIsNone(macro["related_ticker"])
        self.assertIsNone(alphabet["related_ticker"])
        self.assertEqual({item["ticker"] for item in alphabet["entities"]}, {"GOOG", "GOOGL"})

    def test_takeaways_do_not_blend_entity_sentences_or_duplicate_them(self):
        text = "NVIDIA reported revenue growth of 20%. Microsoft announced an acquisition. NVIDIA reported revenue growth of 20%."
        result = analyze_article("Mixed report", text)
        self.assertEqual(len(result["takeaways"]), len(set(result["takeaways"])))
        self.assertTrue(any(item.startswith("Microsoft:") for item in result["takeaways"]))

    def test_pasted_text_analysis_still_works(self):
        request = ArticleAnalysisRequest(text="Revenue rose 12% after the company improved its annual guidance.")
        result = article_analysis(request, db=FakeArticleDatabase(None))
        self.assertEqual(result["title"], request.text)
        self.assertIn("overall", result)

    def test_stored_article_analysis_still_works(self):
        article = types.SimpleNamespace(headline="Revenue rose after stronger demand.")
        result = article_analysis(ArticleAnalysisRequest(article_id=1), db=FakeArticleDatabase(article))
        self.assertEqual(result["title"], article.headline)
        self.assertIn("headline-only", " ".join(result["limitations"]))

    def test_url_extraction_uses_the_same_analysis_pipeline_without_database_writes(self):
        extracted = ExtractedArticle("Issuer results", "NVIDIA reported revenue growth of 20%. The company raised annual guidance.", "https://example.com/report", partial=True)
        with patch("app.api.analysis.extract_article", return_value=extracted):
            result = article_analysis(ArticleAnalysisRequest(url="https://example.com/report"), db=FakeArticleDatabase(None))
        self.assertEqual(result["source_url"], extracted.source_url)
        self.assertTrue(result["extraction_partial"])
        self.assertIn("NVIDIA", str(result["entities"]))
        self.assertIn("first portion", " ".join(result["limitations"]))

    def test_unsupported_url_scheme_is_rejected_by_the_extractor(self):
        with self.assertRaises(ValidationError):
            ArticleAnalysisRequest(url="ftp://example.com/article")

