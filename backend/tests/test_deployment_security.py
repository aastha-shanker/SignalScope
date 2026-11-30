import os
import sys
import types
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("MARKETAUX_API_TOKEN", "test")


class _StubFinBERT:
    def predict(self, text):
        return {"sentiment": "neutral", "confidence": 1.0, "scores": {"positive": 0.0, "negative": 0.0, "neutral": 1.0}}


sys.modules.setdefault("app.services.finbert_service", types.SimpleNamespace(finbert_service=_StubFinBERT()))

from app.core.security import configured_cors_origins  # noqa: E402
from app.main import app  # noqa: E402


class DeploymentSecurityTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_development_origin_is_allowed_and_unconfigured_origin_is_rejected(self):
        allowed = self.client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        self.assertEqual(allowed.headers.get("access-control-allow-origin"), "http://localhost:5173")

        rejected = self.client.get("/api/health", headers={"Origin": "https://unconfigured.example"})
        self.assertIsNone(rejected.headers.get("access-control-allow-origin"))

    def test_production_cors_requires_valid_explicit_https_origins(self):
        with patch.dict(os.environ, {"APP_ENV": "production", "CORS_ALLOWED_ORIGINS": "https://portfolio.example, http://insecure.example, *, not-a-url"}):
            self.assertEqual(configured_cors_origins(), ["https://portfolio.example"])

            cors_app = FastAPI()
            cors_app.add_middleware(
                CORSMiddleware,
                allow_origins=configured_cors_origins(),
                allow_credentials=False,
                allow_methods=["*"],
                allow_headers=["*"],
            )

            @cors_app.get("/")
            def index():
                return {"ok": True}

            cors_client = TestClient(cors_app)
            allowed = cors_client.get("/", headers={"Origin": "https://portfolio.example"})
            rejected = cors_client.get("/", headers={"Origin": "https://unconfigured.example"})
            self.assertEqual(allowed.headers.get("access-control-allow-origin"), "https://portfolio.example")
            self.assertIsNone(rejected.headers.get("access-control-allow-origin"))

        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=False):
            os.environ.pop("CORS_ALLOWED_ORIGINS", None)
            self.assertEqual(configured_cors_origins(), [])

    def test_standard_security_headers_are_present(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertEqual(response.headers["referrer-policy"], "strict-origin-when-cross-origin")
        self.assertEqual(response.headers["x-frame-options"], "DENY")
        self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])

    def test_hsts_is_opt_in_for_https_terminating_deployments(self):
        with patch.dict(os.environ, {"HSTS_ENABLED": "false"}):
            self.assertIsNone(self.client.get("/api/health").headers.get("strict-transport-security"))
        with patch.dict(os.environ, {"HSTS_ENABLED": "true"}):
            self.assertEqual(
                self.client.get("/api/health").headers.get("strict-transport-security"),
                "max-age=31536000; includeSubDomains",
            )
