import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


def load_finbert_module(tokenizer_loader, model_loader):
    """Load an isolated copy while Transformers is mocked; never download a model."""
    path = Path(__file__).resolve().parents[1] / "app" / "services" / "finbert_service.py"
    spec = importlib.util.spec_from_file_location("isolated_finbert_service", path)
    module = importlib.util.module_from_spec(spec)
    fake_torch = MagicMock()
    fake_transformers = MagicMock(
        AutoTokenizer=types.SimpleNamespace(from_pretrained=tokenizer_loader),
        AutoModelForSequenceClassification=types.SimpleNamespace(from_pretrained=model_loader),
    )
    with patch.dict(sys.modules, {spec.name: module, "torch": fake_torch, "transformers": fake_transformers}):
        spec.loader.exec_module(module)
    return module


class FinBERTDeploymentTests(unittest.TestCase):
    def test_production_load_is_local_only_and_revision_pinned(self):
        tokenizer = MagicMock()
        model = MagicMock()
        load_tokenizer = MagicMock(return_value=tokenizer)
        load_model = MagicMock(return_value=model)
        with patch.dict(os.environ, {"APP_ENV": "production", "FINBERT_MODEL_PATH": "preprovisioned-model"}, clear=False):
            module = load_finbert_module(load_tokenizer, load_model)
            service = module.FinBERTService()

        expected = {"revision": module.FinBERTService.MODEL_REVISION, "local_files_only": True}
        load_tokenizer.assert_called_with("preprovisioned-model", **expected)
        load_model.assert_called_with("preprovisioned-model", **expected)
        self.assertEqual(service.model_path, "preprovisioned-model")

    def test_missing_local_model_has_safe_error(self):
        tokenizer_loader = MagicMock(return_value=MagicMock())
        module = load_finbert_module(tokenizer_loader, MagicMock(return_value=MagicMock()))
        tokenizer_loader.side_effect = OSError("/private/path")
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "artifacts are unavailable locally") as error:
                module.FinBERTService(model_path="missing", local_files_only=True)
        self.assertNotIn("/private/path", str(error.exception))
