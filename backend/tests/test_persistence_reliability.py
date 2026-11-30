import asyncio
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from alembic.config import Config
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")


class _StubFinBERT:
    def predict(self, text):
        return {"sentiment": "neutral", "confidence": 1.0, "scores": {"positive": 0.0, "negative": 0.0, "neutral": 1.0}}


sys.modules.setdefault("app.services.finbert_service", types.SimpleNamespace(finbert_service=_StubFinBERT()))

from app.core.database import Base, Settings  # noqa: E402
from app.core.dependencies import get_db  # noqa: E402
from app import main  # noqa: E402
from app.main import app, lifespan  # noqa: E402
from app.services import scheduler_service  # noqa: E402


class PersistenceReliabilityTests(unittest.TestCase):
    def test_database_settings_load_explicit_configuration(self):
        settings = Settings(
            DATABASE_URL="sqlite://",
            MARKETAUX_API_TOKEN="test-token",
            DB_POOL_RECYCLE_SECONDS=123,
        )
        self.assertEqual(settings.DATABASE_URL, "sqlite://")
        self.assertEqual(settings.DB_POOL_RECYCLE_SECONDS, 123)

    def test_session_dependency_always_closes_session(self):
        session = MagicMock()
        with patch("app.core.dependencies.SessionLocal", return_value=session):
            dependency = get_db()
            self.assertIs(next(dependency), session)
            dependency.close()
        session.close.assert_called_once()

    def test_migration_configuration_discovers_initial_revision(self):
        backend_root = Path(__file__).resolve().parents[1]
        config = Config(str(backend_root / "alembic.ini"))
        script = ScriptDirectory.from_config(config)
        self.assertEqual(script.get_current_head(), "20261129_01")
        self.assertIsNotNone(script.get_revision("20261129_01"))
        self.assertEqual(
            {table.name for table in Base.metadata.sorted_tables},
            {"stocks", "news_articles", "news_article_entities", "sentiment_results"},
        )

    def test_initial_migration_applies_to_an_isolated_in_memory_database(self):
        backend_root = Path(__file__).resolve().parents[1]
        config = Config(str(backend_root / "alembic.ini"))
        engine = create_engine("sqlite://")
        try:
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                self.assertEqual(
                    set(inspect(connection).get_table_names()),
                    {"alembic_version", "stocks", "news_articles", "news_article_entities", "sentiment_results"},
                )
        finally:
            engine.dispose()

    def test_database_health_hides_driver_errors(self):
        with patch.object(main.engine, "connect", side_effect=RuntimeError("database password leaked")):
            self.assertEqual(main.database_health(), {"status": "error", "message": "Database unavailable."})

    def test_scheduler_does_not_register_duplicate_job_when_running(self):
        fake_scheduler = MagicMock()
        fake_scheduler.running = False
        fake_scheduler.get_job.return_value = types.SimpleNamespace(next_run_time="later")
        with patch.object(scheduler_service, "scheduler", fake_scheduler):
            scheduler_service.start_scheduler()
            fake_scheduler.running = True
            scheduler_service.start_scheduler()
        self.assertEqual(fake_scheduler.add_job.call_count, 2)
        fake_scheduler.start.assert_called_once()

    def test_scheduler_shutdown_is_idempotent(self):
        fake_scheduler = MagicMock()
        fake_scheduler.running = True
        with patch.object(scheduler_service, "scheduler", fake_scheduler):
            scheduler_service.stop_scheduler()
            fake_scheduler.running = False
            scheduler_service.stop_scheduler()
        fake_scheduler.shutdown.assert_called_once_with(wait=False)

    def test_lifespan_stops_scheduler_when_application_exits(self):
        async def exercise_lifespan():
            with patch("app.main.start_scheduler") as start, patch("app.main.stop_scheduler") as stop:
                async with lifespan(app):
                    start.assert_called_once()
                stop.assert_called_once()

        asyncio.run(exercise_lifespan())
