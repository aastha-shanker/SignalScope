
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class SentimentResult(Base):
    __tablename__ = "sentiment_results"

    __table_args__ = (
        CheckConstraint(
            "sentiment_label IN ('positive', 'negative', 'neutral')",
            name="valid_sentiment_label"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    article_id: Mapped[int] = mapped_column(
        ForeignKey("news_articles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False
    )

    sentiment_label: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    positive_score: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    negative_score: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    neutral_score: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    article: Mapped["NewsArticle"] = relationship(
        back_populates="sentiment"
    )
