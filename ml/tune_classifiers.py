
import time
import joblib
import pandas as pd

from pathlib import Path
from itertools import product

from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)


# --------------------------------------------------
# PATHS
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parent.parent

TRAIN_PATH = ROOT_DIR / "data/processed/experiments/train.csv"
VALIDATION_PATH = ROOT_DIR / "data/processed/experiments/validation.csv"

RESULTS_DIR = ROOT_DIR / "results/experiments"
MODELS_DIR = ROOT_DIR / "models/experiments"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

print("\nLoading experiment datasets...")

train_df = pd.read_csv(TRAIN_PATH)
val_df = pd.read_csv(VALIDATION_PATH)

X_train = train_df["sentence"]
y_train = train_df["label"]

X_val = val_df["sentence"]
y_val = val_df["label"]

print(f"Training samples: {len(X_train)}")
print(f"Validation samples: {len(X_val)}")


# --------------------------------------------------
# EXPERIMENT CONFIGURATION
# --------------------------------------------------

C_VALUES = [0.1, 0.5, 1, 2, 5, 10]
CLASS_WEIGHTS = [None, "balanced"]

ALGORITHMS = {
    "Logistic Regression": LogisticRegression,
    "Linear SVM": LinearSVC
}

LABELS = ["negative", "neutral", "positive"]

results = []


# --------------------------------------------------
# MODEL TUNING
# --------------------------------------------------

for algorithm_name, algorithm_class in ALGORITHMS.items():

    print("\n" + "=" * 65)
    print(f"TUNING: {algorithm_name}")
    print("=" * 65)

    best_f1 = -1
    best_pipeline = None
    best_config = None
    best_predictions = None

    for C, class_weight in product(C_VALUES, CLASS_WEIGHTS):

        # Fresh classifier for every experiment
        if algorithm_name == "Logistic Regression":
            classifier = algorithm_class(
                C=C,
                class_weight=class_weight,
                max_iter=3000,
                random_state=42
            )
        else:
            classifier = algorithm_class(
                C=C,
                class_weight=class_weight,
                max_iter=5000,
                random_state=42
            )

        pipeline = Pipeline([
            (
                "tfidf",
                TfidfVectorizer(
                    max_features=5000,
                    ngram_range=(1, 1),
                    min_df=1,
                    max_df=0.90,
                    sublinear_tf=False,
                    stop_words=None
                )
            ),
            ("classifier", classifier)
        ])

        start_time = time.perf_counter()

        pipeline.fit(X_train, y_train)
        predictions = pipeline.predict(X_val)

        elapsed_time = time.perf_counter() - start_time

        accuracy = accuracy_score(y_val, predictions)

        macro_precision = precision_score(
            y_val,
            predictions,
            average="macro",
            zero_division=0
        )

        macro_recall = recall_score(
            y_val,
            predictions,
            average="macro",
            zero_division=0
        )

        macro_f1 = f1_score(
            y_val,
            predictions,
            average="macro",
            zero_division=0
        )

        result = {
            "algorithm": algorithm_name,
            "C": C,
            "class_weight": str(class_weight),
            "accuracy": accuracy,
            "macro_precision": macro_precision,
            "macro_recall": macro_recall,
            "macro_f1": macro_f1,
            "training_time_seconds": elapsed_time
        }

        results.append(result)

        print(
            f"C={C:<4} | "
            f"class_weight={str(class_weight):<8} | "
            f"Accuracy={accuracy:.4f} | "
            f"Macro F1={macro_f1:.4f}"
        )

        if macro_f1 > best_f1:
            best_f1 = macro_f1
            best_pipeline = pipeline
            best_config = result.copy()
            best_predictions = predictions

    # --------------------------------------------------
    # SAVE BEST MODEL FOR THIS ALGORITHM
    # --------------------------------------------------

    filename = (
        "best_logistic_regression_tuned.pkl"
        if algorithm_name == "Logistic Regression"
        else "best_linear_svm_tuned.pkl"
    )

    model_path = MODELS_DIR / filename

    joblib.dump(best_pipeline, model_path)

    print("\nBest configuration:")
    print(best_config)

    print("\nClassification Report:")
    print(
        classification_report(
            y_val,
            best_predictions,
            labels=LABELS,
            zero_division=0
        )
    )

    print("Confusion Matrix:")
    print(confusion_matrix(y_val, best_predictions, labels=LABELS))

    print(f"\nSaved model: {model_path}")


# --------------------------------------------------
# SAVE EXPERIMENT RESULTS
# --------------------------------------------------

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    by=["macro_f1", "macro_recall", "accuracy"],
    ascending=False
)

results_path = RESULTS_DIR / "classifier_tuning.csv"

results_df.to_csv(results_path, index=False)


# --------------------------------------------------
# FINAL LEADERBOARD
# --------------------------------------------------

print("\n" + "=" * 75)
print("CLASSIFIER TUNING LEADERBOARD")
print("=" * 75)

print(
    results_df[
        [
            "algorithm",
            "C",
            "class_weight",
            "accuracy",
            "macro_precision",
            "macro_recall",
            "macro_f1"
        ]
    ].to_string(index=False)
)

print("\nExperiment completed successfully!")
print(f"Results saved to: {results_path}")
