
from datetime import datetime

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

            sentiment = finbert_service.predict(headline)

            published_at = article_data.get("published_at")

            if published_at:
                published_at = datetime.fromisoformat(
                    published_at.replace("Z", "+00:00")
                )

            with db.begin_nested():
                existing = db.query(NewsArticle).filter(
                    NewsArticle.article_url == article_url
                ).first()

                if existing:
                    is_duplicate = True
                else:
                    is_duplicate = False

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

                    news.sentiment = SentimentResult(
                        sentiment_label=sentiment["sentiment"],
                        positive_score=sentiment["scores"]["positive"],
                        negative_score=sentiment["scores"]["negative"],
                        neutral_score=sentiment["scores"]["neutral"]
                    )

                    db.add(news)
                    db.flush()

                    article_result = {
                        "article_id": news.id,
                        "headline": headline,
                        "ticker": news.related_ticker,
                        "sentiment": sentiment["sentiment"],
                        "confidence": sentiment["confidence"]
                    }

            if is_duplicate:
                stats["skipped"] += 1
            else:
                stats["inserted"] += 1
                stats["results"].append(article_result)

        except Exception as error:
            print(f"Failed to process article: {error}")
            stats["failed"] += 1
            continue
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return stats
