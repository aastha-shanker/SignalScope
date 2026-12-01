from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_NAME = "ProsusAI/finbert"
MODEL_REVISION = "2280066c35926ed43b2719a19c9dc5883146e4b1"
LABELS = {0: "positive", 1: "negative", 2: "neutral"}

_tokenizer = None
_model = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _tokenizer, _model
    _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, revision=MODEL_REVISION)
    _model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, revision=MODEL_REVISION)
    _model.to(torch.device("cpu"))
    _model.eval()
    yield


app = FastAPI(title="SignalScope FinBERT Service", version="1.0.0", lifespan=lifespan)


class PredictRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=12000)


class BatchPredictRequest(BaseModel):
    texts: list[str] = Field(..., min_length=1, max_length=64)


def _score_texts(texts: list[str]) -> list[dict]:
    if _tokenizer is None or _model is None:
        raise HTTPException(status_code=503, detail="FinBERT model is still loading.")

    cleaned = [t.strip() for t in texts]
    if any(not t for t in cleaned):
        raise HTTPException(status_code=400, detail="Input text cannot be empty.")

    inputs = _tokenizer(
        cleaned,
        return_tensors="pt",
        truncation=True,
        max_length=512,
        padding=True,
    )
    with torch.inference_mode():
        outputs = _model(**inputs)

    probabilities = torch.softmax(outputs.logits, dim=1)
    results: list[dict] = []
    for row in probabilities:
        scores = {LABELS[i]: round(float(row[i].item()), 4) for i in range(len(LABELS))}
        predicted = max(scores, key=scores.get)  # type: ignore[arg-type]
        results.append(
            {
                "sentiment": predicted,
                "confidence": scores[predicted],
                "scores": scores,
            }
        )
    return results


@app.get("/health")
def health():
    return {
        "status": "healthy" if _model is not None else "loading",
        "model": MODEL_NAME,
    }


@app.post("/predict")
def predict(request: PredictRequest):
    return _score_texts([request.text])[0]


@app.post("/predict-batch")
def predict_batch(request: BatchPredictRequest):
    return {"results": _score_texts(request.texts)}
