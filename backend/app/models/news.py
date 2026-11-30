
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    headline: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    source: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    article_url: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
        unique=True
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    related_ticker: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    sentiment: Mapped["SentimentResult | None"] = relationship(
        back_populates="article",
        uselist=False,
        cascade="all, delete-orphan"
    )

    entities: Mapped[list["NewsArticleEntity"]] = relationship(
        back_populates="article",
        cascade="all, delete-orphan"
    )


class NewsArticleEntity(Base):
    """Text-supported provider entity retained independently from the optional primary ticker."""
    __tablename__ = "news_article_entities"
    __table_args__ = (UniqueConstraint("article_id", "ticker", "name", name="uq_article_entity"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("news_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    ticker: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    article: Mapped["NewsArticle"] = relationship(back_populates="entities")
