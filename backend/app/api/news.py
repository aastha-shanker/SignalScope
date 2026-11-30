
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_db
from app.models.news import NewsArticle
from app.services.scheduler_service import ingestion_status

router = APIRouter(prefix="/api/news", tags=["News"])


@router.get("/status")
def get_ingestion_status():
    return ingestion_status()


@router.get("")
def get_news(
    ticker: str | None = None,
    sentiment: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    query = (
        db.query(NewsArticle)
        .options(joinedload(NewsArticle.sentiment), joinedload(NewsArticle.entities))
    )

    if ticker:
        query = query.filter(
            NewsArticle.related_ticker == ticker.strip().upper()
        )

    if sentiment:
        sentiment = sentiment.strip().lower()

        if sentiment not in ["positive", "negative", "neutral"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid sentiment filter."
            )

        query = query.join(NewsArticle.sentiment).filter(
            NewsArticle.sentiment.has(
                sentiment_label=sentiment
            )
        )

    total = query.count()

    articles = (
    query
    .order_by(
        NewsArticle.published_at.desc().nullslast(),
        NewsArticle.id.desc()
    )
    .offset(skip)
    .limit(limit)
    .all()
)

    return {
    "total": total,
    "count": len(articles),
    "skip": skip,
    "limit": limit,
    "articles": [
            {
                "article_id": article.id,
                "headline": article.headline,
                "source": article.source,
                "article_url": article.article_url,
                "published_at": article.published_at,
                "ingested_at": article.created_at,
                "related_ticker": article.related_ticker,
                "entities": [
                    {"ticker": entity.ticker, "name": entity.name}
                    for entity in article.entities
                ],
                "sentiment": (
                    article.sentiment.sentiment_label
                    if article.sentiment else None
                ),
                "scores": (
                    {
                        "positive": article.sentiment.positive_score,
                        "negative": article.sentiment.negative_score,
                        "neutral": article.sentiment.neutral_score
                    }
                    if article.sentiment else None
                )
            }
            for article in articles
        ]
    }
