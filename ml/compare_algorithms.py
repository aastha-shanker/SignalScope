
import pandas as pd
import joblib

from pathlib import Path

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.naive_bayes import ComplementNB, MultinomialNB

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)


# ==========================================
# PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "processed" / "experiments"
MODEL_DIR = PROJECT_ROOT / "models" / "experiments"
RESULT_DIR = PROJECT_ROOT / "results" / "experiments"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
RESULT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# LOAD DATA
# ==========================================

print("Loading experiment datasets...")

train_df = pd.read_csv(DATA_DIR / "train.csv")
val_df = pd.read_csv(DATA_DIR / "validation.csv")

X_train = train_df["sentence"]
y_train = train_df["label"]

X_val = val_df["sentence"]
y_val = val_df["label"]

print("Training samples:", len(X_train))
print("Validation samples:", len(X_val))


# ==========================================
# DEFINE ALGORITHMS
# ==========================================

algorithms = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42
    ),

    "Linear SVM": LinearSVC(
        class_weight="balanced",
        random_state=42
    ),

    "Complement Naive Bayes": ComplementNB(),

    "Multinomial Naive Bayes": MultinomialNB()
}


# ==========================================
# TRAIN AND EVALUATE
# ==========================================

results = []

for name, classifier in algorithms.items():

    print("\n" + "=" * 60)
    print("Training:", name)
    print("=" * 60)

    pipeline = Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                max_features=10000,
                ngram_range=(1, 2),
                stop_words=None
            )
        ),
        ("classifier", classifier)
    ])

    # Fit TF-IDF and classifier using training data only
    pipeline.fit(X_train, y_train)

    # Predict validation data
    predictions = pipeline.predict(X_val)

    # Calculate metrics
    accuracy = accuracy_score(y_val, predictions)

    macro_precision = precision_score(
        y_val, predictions, average="macro", zero_division=0
    )

    macro_recall = recall_score(
        y_val, predictions, average="macro", zero_division=0
    )

    macro_f1 = f1_score(
        y_val, predictions, average="macro", zero_division=0
    )

    print(f"Accuracy:        {accuracy:.4f}")
    print(f"Macro Precision: {macro_precision:.4f}")
    print(f"Macro Recall:    {macro_recall:.4f}")
    print(f"Macro F1:        {macro_f1:.4f}")

    print("\nClassification Report:")
    print(classification_report(
        y_val,
        predictions,
        zero_division=0
    ))

    print("Confusion Matrix:")
    print(confusion_matrix(
        y_val,
        predictions,
        labels=["negative", "neutral", "positive"]
    ))

    # Store metrics
    results.append({
        "algorithm": name,
        "accuracy": accuracy,
        "macro_precision": macro_precision,
        "macro_recall": macro_recall,
        "macro_f1": macro_f1
    })

    # Save this experiment's model separately
    model_filename = (
        name.lower().replace(" ", "_") + "_baseline.pkl"
    )

    joblib.dump(
        pipeline,
        MODEL_DIR / model_filename
    )

    print("\nSaved model:", model_filename)


# ==========================================
# SAVE COMPARISON
# ==========================================

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    by="macro_f1",
    ascending=False
)

results_path = RESULT_DIR / "algorithm_comparison.csv"

results_df.to_csv(results_path, index=False)

print("\n" + "=" * 60)
print("FINAL ALGORITHM COMPARISON")
print("=" * 60)

print(results_df.to_string(index=False))

print("\nResults saved to:", results_path)
print("\nBaseline algorithm comparison completed!")
