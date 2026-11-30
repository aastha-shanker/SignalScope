from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class SentimentRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="Financial news or market-related text"
    )


class SentimentResponse(BaseModel):
    sentiment: str
    confidence: float
    scores: dict[str, float]


class ArticleSentimentRequest(BaseModel):
    headline: str = Field(..., min_length=1, max_length=500)
    source: str = Field(..., min_length=1, max_length=150)
    article_url: HttpUrl
    published_at: datetime | None = None
    related_ticker: str | None = Field(default=None, max_length=10)


class ArticleSentimentResponse(BaseModel):
    
    article_id: int | None = None
    headline: str
    source: str
    article_url: str
    related_ticker: str | None
    sentiment: str
    confidence: float
    scores: dict[str, float]
