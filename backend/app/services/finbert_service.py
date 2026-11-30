
import os

import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification


class FinBERTService:
    MODEL_NAME = "ProsusAI/finbert"
    # Reviewed immutable upstream revision with the safetensors model variant.
    MODEL_REVISION = "2280066c35926ed43b2719a19c9dc5883146e4b1"

    def __init__(self, model_path: str | None = None, local_files_only: bool | None = None):
        self.device = torch.device("cpu")
        self.model_path = model_path or os.getenv("FINBERT_MODEL_PATH") or self.MODEL_NAME
        production = os.getenv("APP_ENV", "development").strip().lower() in {"production", "prod"}
        self.local_files_only = production if local_files_only is None else local_files_only

        print("Loading FinBERT model...")
        try:
            options = {"revision": self.MODEL_REVISION, "local_files_only": self.local_files_only}
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_path, **options)
            self.model = AutoModelForSequenceClassification.from_pretrained(self.model_path, **options)
        except OSError as exc:
            if self.local_files_only:
                raise RuntimeError(
                    "FinBERT model artifacts are unavailable locally. Provision the reviewed model before starting production."
                ) from exc
            raise RuntimeError("FinBERT model could not be loaded. Check the local model configuration.") from exc

        self.model.to(self.device)
        self.model.eval()

        self.labels = {
            0: "positive",
            1: "negative",
            2: "neutral"
        }

        print("FinBERT loaded successfully!")

    def predict(self, sentence: str):
        if not sentence or not sentence.strip():
            raise ValueError("Input sentence cannot be empty.")

        inputs = self.tokenizer(
            sentence,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True
        )

        inputs = {
            key: value.to(self.device)
            for key, value in inputs.items()
        }

        with torch.inference_mode():
            outputs = self.model(**inputs)

        probabilities = torch.softmax(outputs.logits, dim=1)[0]

        scores = {
            self.labels[i]: round(probabilities[i].item(), 4)
            for i in range(len(self.labels))
        }

        predicted_label = max(scores, key=scores.get)

        return {
            "sentiment": predicted_label,
            "confidence": scores[predicted_label],
            "scores": scores
        }


# Load one shared model instance
finbert_service = FinBERTService()
