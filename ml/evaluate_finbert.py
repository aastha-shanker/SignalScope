
import torch
import pandas as pd

from pathlib import Path
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    f1_score
)

ROOT = Path(__file__).resolve().parent.parent

DATA_PATH = ROOT / "data/processed/experiments/validation.csv"
OUTPUT_DIR = ROOT / "results/experiments"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_NAME = "ProsusAI/finbert"

print("Loading validation dataset...")
df = pd.read_csv(DATA_PATH)

sentences = df["sentence"].tolist()
actual_labels = df["label"].tolist()

print("Loading FinBERT tokenizer and model...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME)

model.eval()

print("FinBERT labels:", model.config.id2label)

predictions = []
confidence_scores = []

print("\nRunning FinBERT inference on CPU...")

BATCH_SIZE = 16

for start in range(0, len(sentences), BATCH_SIZE):

    batch = sentences[start:start + BATCH_SIZE]

    inputs = tokenizer(
        batch,
        padding=True,
        truncation=True,
        max_length=128,
        return_tensors="pt"
    )

    with torch.no_grad():
        outputs = model(**inputs)
        probabilities = torch.softmax(outputs.logits, dim=1)

    batch_predictions = torch.argmax(
        probabilities, dim=1
    ).tolist()

    for i, prediction in enumerate(batch_predictions):
        label = model.config.id2label[prediction].lower()
        predictions.append(label)
        confidence_scores.append(
            probabilities[i].tolist()
        )

    print(
        f"Processed {min(start + BATCH_SIZE, len(sentences))}"
        f"/{len(sentences)}"
    )

# Evaluation
labels = ["negative", "neutral", "positive"]

print("\n========== FINBERT EVALUATION ==========")

print("Accuracy:", accuracy_score(actual_labels, predictions))

print("\nClassification Report:")
print(classification_report(
    actual_labels,
    predictions,
    labels=labels,
    zero_division=0
))

print("\nConfusion Matrix:")
print(confusion_matrix(
    actual_labels,
    predictions,
    labels=labels
))

# Save predictions
results = df.copy()
results["finbert_prediction"] = predictions
results["finbert_confidence"] = [
    max(scores) for scores in confidence_scores
]

label_to_index = {
    str(label).lower(): int(index)
    for index, label in model.config.id2label.items()
}

for label in ["negative", "neutral", "positive"]:
    results[f"finbert_{label}_score"] = [
        float(scores[label_to_index[label]])
        for scores in confidence_scores
    ]
    
results["correct"] = (
    results["label"] == results["finbert_prediction"]
)

output_path = OUTPUT_DIR / "finbert_validation_results.csv"

results.to_csv(output_path, index=False)

print("\nMacro F1:", f1_score(
    actual_labels,
    predictions,
    labels=labels,
    average="macro",
    zero_division=0
))

print("\nFinBERT evaluation completed!")
print("Results saved to:", output_path)
