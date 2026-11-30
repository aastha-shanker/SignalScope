
import joblib
import pandas as pd

from pathlib import Path
from sklearn.metrics import classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parent.parent

DATA_PATH = ROOT / "data/processed/experiments/validation.csv"

MODEL_PATH = (
    ROOT / "models/experiments/best_linear_svm_tuned.pkl"
)

OUTPUT_DIR = ROOT / "results/experiments"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("Loading validation dataset and tuned model...")

df = pd.read_csv(DATA_PATH)
model = joblib.load(MODEL_PATH)

X = df["sentence"]
y_true = df["label"]

predictions = model.predict(X)

# Classification report
print("\n========== CLASSIFICATION REPORT ==========")

print(classification_report(
    y_true,
    predictions,
    labels=["negative", "neutral", "positive"],
    zero_division=0
))

# Confusion matrix
print("\n========== CONFUSION MATRIX ==========")

cm = confusion_matrix(
    y_true,
    predictions,
    labels=["negative", "neutral", "positive"]
)

print(pd.DataFrame(
    cm,
    index=["Actual Negative", "Actual Neutral", "Actual Positive"],
    columns=["Predicted Negative", "Predicted Neutral", "Predicted Positive"]
))

# Identify incorrect predictions
df["predicted_label"] = predictions
df["correct"] = df["label"] == df["predicted_label"]

errors = df[~df["correct"]].copy()

errors["error_type"] = (
    errors["label"] + " -> " + errors["predicted_label"]
)

# Save all misclassified sentences
error_path = OUTPUT_DIR / "misclassified_samples.csv"

errors.to_csv(error_path, index=False)

print("\n========== ERROR SUMMARY ==========")

print("Total validation samples:", len(df))
print("Correct predictions:", df["correct"].sum())
print("Incorrect predictions:", len(errors))

print("\nError types:")
print(errors["error_type"].value_counts())

print("\n========== MISCLASSIFIED SENTENCES ==========")

for _, row in errors.head(30).iterrows():
    print("\nSentence:", row["sentence"])
    print("Actual:", row["label"])
    print("Predicted:", row["predicted_label"])
    print("Error:", row["error_type"])

print("\nFull error dataset saved to:", error_path)
