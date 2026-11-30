
import time
import joblib
import torch
import pandas as pd

from pathlib import Path
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification
)

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

ROOT = Path(__file__).resolve().parent.parent

TEST_PATH = ROOT / "data/processed/experiments/test.csv"

SVM_PATH = ROOT / "models/experiments/best_linear_svm_tuned.pkl"

LR_PATH = ROOT / "models/experiments/best_logistic_regression_tuned.pkl"

OUTPUT_DIR = ROOT / "results/experiments"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FINBERT_NAME = "ProsusAI/finbert"
LABELS = ["negative", "neutral", "positive"]

print("Loading untouched final test dataset...")

df = pd.read_csv(TEST_PATH)

X = df["sentence"].tolist()
y_true = df["label"].tolist()

print("Test samples:", len(df))

all_results = []
prediction_data = df.copy()


def evaluate_model(name, predictions, elapsed):

    accuracy = accuracy_score(y_true, predictions)

    macro_precision = precision_score(
        y_true, predictions,
        average="macro", zero_division=0
    )

    macro_recall = recall_score(
        y_true, predictions,
        average="macro", zero_division=0
    )

    macro_f1 = f1_score(
        y_true, predictions,
        average="macro", zero_division=0
    )

    print("\n" + "=" * 60)
    print(name)
    print("=" * 60)

    print("Accuracy:", accuracy)
    print("Macro F1:", macro_f1)

    print("\nClassification Report:")

    print(classification_report(
        y_true,
        predictions,
        labels=LABELS,
        zero_division=0
    ))

    print("\nConfusion Matrix:")

    print(confusion_matrix(
        y_true,
        predictions,
        labels=LABELS
    ))

    all_results.append({
        "model": name,
        "accuracy": accuracy,
        "macro_precision": macro_precision,
        "macro_recall": macro_recall,
        "macro_f1": macro_f1,
        "inference_time_seconds": elapsed
    })

    prediction_data[name.lower().replace(" ", "_") + "_prediction"] = predictions


# --------------------------------------------------
# 1. LINEAR SVM
# --------------------------------------------------

print("\nLoading tuned Linear SVM...")

svm = joblib.load(SVM_PATH)

start = time.perf_counter()
svm_predictions = svm.predict(X)
svm_time = time.perf_counter() - start

evaluate_model("Linear SVM", svm_predictions, svm_time)


# --------------------------------------------------
# 2. LOGISTIC REGRESSION
# --------------------------------------------------

print("\nLoading tuned Logistic Regression...")

lr = joblib.load(LR_PATH)

start = time.perf_counter()
lr_predictions = lr.predict(X)
lr_time = time.perf_counter() - start

evaluate_model(
    "Logistic Regression",
    lr_predictions,
    lr_time
)


# --------------------------------------------------
# 3. FINBERT
# --------------------------------------------------

print("\nLoading FinBERT...")

tokenizer = AutoTokenizer.from_pretrained(FINBERT_NAME)

finbert = AutoModelForSequenceClassification.from_pretrained(
    FINBERT_NAME
)

finbert.eval()

label_mapping = {
    int(index): label.lower()
    for index, label in finbert.config.id2label.items()
}

finbert_predictions = []

start = time.perf_counter()

BATCH_SIZE = 16

for i in range(0, len(X), BATCH_SIZE):

    batch = X[i:i + BATCH_SIZE]

    inputs = tokenizer(
        batch,
        padding=True,
        truncation=True,
        max_length=128,
        return_tensors="pt"
    )

    with torch.no_grad():
        outputs = finbert(**inputs)

    predicted_ids = torch.argmax(
        outputs.logits,
        dim=1
    ).tolist()

    finbert_predictions.extend(
        [label_mapping[index] for index in predicted_ids]
    )

finbert_time = time.perf_counter() - start

evaluate_model(
    "FinBERT",
    finbert_predictions,
    finbert_time
)


# --------------------------------------------------
# SAVE RESULTS
# --------------------------------------------------

leaderboard = pd.DataFrame(all_results)

leaderboard = leaderboard.sort_values(
    by="macro_f1",
    ascending=False
)

leaderboard.to_csv(
    OUTPUT_DIR / "final_test_comparison.csv",
    index=False
)

prediction_data.to_csv(
    OUTPUT_DIR / "final_test_predictions.csv",
    index=False
)

print("\n" + "=" * 65)
print("FINAL TEST SET MODEL COMPARISON")
print("=" * 65)

print(leaderboard.to_string(index=False))

print("\nSaved:")
print(OUTPUT_DIR / "final_test_comparison.csv")
print(OUTPUT_DIR / "final_test_predictions.csv")

print("\nFinal evaluation completed!")
