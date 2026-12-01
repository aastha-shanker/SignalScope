from datetime import datetime
import logging

from sqlalchemy.orm import Session

from app.models.news import NewsArticle, NewsArticleEntity
from app.models.sentiment import SentimentResult
from app.core.database import settings
from app.services.news_service import (
    fetch_financial_news,
    normalize_article,
)
from app.services.news_relevance_service import classify_financial_relevance
from app.services.finbert_service import finbert_service

logger = logging.getLogger(__name__)


def ingest_market_news(
    db: Session,
    symbols=None,
    limit=3
):
    articles = fetch_financial_news(
        symbols=symbols,
        limit=limit
    )

    stats = {
        "fetched": len(articles),
        "inserted": 0,
        "saved": 0,
        "analyzed": 0,
        "pending_sentiment": 0,
        "skipped": 0,
        "rejected": 0,
        "failed": 0,
        "results": []
    }

    for raw_article in articles:
        try:
            decision = classify_financial_relevance(raw_article, settings.NEWS_RELEVANCE_THRESHOLD)
            if not decision.accepted:
                stats["rejected"] += 1
                continue
            article_data = normalize_article(raw_article)

            headline = article_data.get("headline")
            article_url = article_data.get("article_url")

            if not headline or not article_url:
                stats["failed"] += 1
                continue

            published_at = article_data.get("published_at")
            if published_at:
                published_at = datetime.fromisoformat(
                    published_at.replace("Z", "+00:00")
                )

            existing = db.query(NewsArticle).filter(
                NewsArticle.article_url == article_url
            ).first()

            if existing:
                stats["skipped"] += 1
                continue

            sentiment = None
            try:
                sentiment = finbert_service.predict(headline)
            except Exception as sentiment_error:
                logger.warning(
                    "Sentiment inference unavailable for article; saving with NULL sentiment (category=%s): %s",
                    type(sentiment_error).__name__,
                    sentiment_error,
                )

            with db.begin_nested():
                news = NewsArticle(
                    headline=headline,
                    source=article_data.get("source") or "Unknown",
                    article_url=article_url,
                    published_at=published_at,
                    related_ticker=article_data.get("related_ticker")
                )

                news.entities = [
                    NewsArticleEntity(ticker=entity.get("ticker"), name=entity.get("name"))
                    for entity in article_data.get("entities", [])
                ]

                if sentiment is not None:
                    news.sentiment = SentimentResult(
                        sentiment_label=sentiment["sentiment"],
                        positive_score=sentiment["scores"]["positive"],
                        negative_score=sentiment["scores"]["negative"],
                        neutral_score=sentiment["scores"]["neutral"]
                    )
                    stats["analyzed"] += 1
                else:
                    stats["pending_sentiment"] += 1

                db.add(news)
                db.flush()

                article_result = {
                    "article_id": news.id,
                    "headline": headline,
                    "ticker": news.related_ticker,
                    "sentiment": sentiment["sentiment"] if sentiment is not None else None,
                    "confidence": sentiment["confidence"] if sentiment is not None else None,
                }

            stats["inserted"] += 1
            stats["saved"] += 1
            stats["results"].append(article_result)

        except Exception as error:
            logger.error("Failed to process article (category=%s): %s", type(error).__name__, error)
            stats["failed"] += 1
            continue

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    backfill_missing_sentiments(db=db, limit=5)

    logger.info(
        "News ingestion summary | fetched=%s saved=%s analyzed=%s pending_sentiment=%s skipped=%s rejected=%s failed=%s",
        stats["fetched"],
        stats["saved"],
        stats["analyzed"],
        stats["pending_sentiment"],
        stats["skipped"],
        stats["rejected"],
        stats["failed"],
    )

    return stats


def backfill_missing_sentiments(db: Session, limit: int = 10) -> dict:
    """Safely retry sentiment analysis for stored articles that currently have NULL sentiment."""
    pending = (
        db.query(NewsArticle)
        .filter(~NewsArticle.sentiment.has())
        .order_by(NewsArticle.id.desc())
        .limit(limit)
        .all()
    )
    summary = {"checked": len(pending), "updated": 0, "failed": 0}
    if not pending:
        return summary

    for article in pending:
        try:
            sentiment = finbert_service.predict(article.headline)
            with db.begin_nested():
                article.sentiment = SentimentResult(
                    sentiment_label=sentiment["sentiment"],
                    positive_score=sentiment["scores"]["positive"],
                    negative_score=sentiment["scores"]["negative"],
                    neutral_score=sentiment["scores"]["neutral"],
                )
            summary["updated"] += 1
        except Exception as exc:
            summary["failed"] += 1
            logger.warning(
                "Backfill sentiment skipped for article_id=%s (category=%s): %s",
                article.id,
                type(exc).__name__,
                exc,
            )
            # Stop early if the remote inference service is unreachable/unconfigured.
            break

    if summary["updated"] > 0:
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise

    return summary
