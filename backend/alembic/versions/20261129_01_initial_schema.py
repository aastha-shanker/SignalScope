"""Initial schema matching the existing SQLAlchemy models.

Revision ID: 20261129_01
Revises:
Create Date: 2026-11-29
"""

from alembic import op
import sqlalchemy as sa


revision = "20261129_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stocks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ticker", sa.String(length=10), nullable=False),
        sa.Column("company_name", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stocks_id", "stocks", ["id"], unique=False)
    op.create_index("ix_stocks_ticker", "stocks", ["ticker"], unique=True)

    op.create_table(
        "news_articles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("headline", sa.String(length=500), nullable=False),
        sa.Column("source", sa.String(length=150), nullable=False),
        sa.Column("article_url", sa.String(length=1000), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("related_ticker", sa.String(length=10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("article_url"),
    )
    op.create_index("ix_news_articles_id", "news_articles", ["id"], unique=False)
    op.create_index("ix_news_articles_related_ticker", "news_articles", ["related_ticker"], unique=False)

    op.create_table(
        "news_article_entities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("article_id", sa.Integer(), nullable=False),
        sa.Column("ticker", sa.String(length=32), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["article_id"], ["news_articles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("article_id", "ticker", "name", name="uq_article_entity"),
    )
    op.create_index("ix_news_article_entities_article_id", "news_article_entities", ["article_id"], unique=False)
    op.create_index("ix_news_article_entities_ticker", "news_article_entities", ["ticker"], unique=False)

    op.create_table(
        "sentiment_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("article_id", sa.Integer(), nullable=False),
        sa.Column("sentiment_label", sa.String(length=20), nullable=False),
        sa.Column("positive_score", sa.Float(), nullable=False),
        sa.Column("negative_score", sa.Float(), nullable=False),
        sa.Column("neutral_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("sentiment_label IN ('positive', 'negative', 'neutral')", name="valid_sentiment_label"),
        sa.ForeignKeyConstraint(["article_id"], ["news_articles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("article_id"),
    )
    op.create_index("ix_sentiment_results_id", "sentiment_results", ["id"], unique=False)


def downgrade() -> None:
    raise NotImplementedError("The initial schema migration is intentionally non-reversible to protect existing data.")
