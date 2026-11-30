
import pandas as pd
import time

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
    f1_score
)


# ==========================================
# PATHS
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT / "data" / "processed" / "experiments"
RESULT_DIR = ROOT / "results" / "experiments"

RESULT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# LOAD DATA
# ==========================================

print("Loading experiment datasets...")

train = pd.read_csv(DATA_DIR / "train.csv")
val = pd.read_csv(DATA_DIR / "validation.csv")

X_train = train["sentence"]
y_train = train["label"]

X_val = val["sentence"]
y_val = val["label"]


# ==========================================
# TF-IDF CONFIGURATIONS
# ==========================================

configs = list(product(
    [5000, 10000, 20000, None],
    [(1, 1), (1, 2), (1, 3)],
    [1, 2, 3],
    [0.90, 0.95, 1.0],
    [True, False]
))

# 4 x 3 x 3 x 3 x 2 = 216 configurations
# Use a manageable subset initially.

configs = configs[:40]

algorithms = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42
    ),

    "Linear SVM": LinearSVC(
        class_weight="balanced",
        random_state=42
    )
}


# ==========================================
# EXPERIMENT
# ==========================================

results = []

total = len(configs) * len(algorithms)
counter = 0

for config in configs:

    max_features, ngram, min_df, max_df, sublinear = config

    for algorithm_name, classifier in algorithms.items():

        counter += 1

        print(f"\nExperiment {counter}/{total}")
        print("Algorithm:", algorithm_name)
        print("TF-IDF:", config)

        pipeline = Pipeline([
            (
                "tfidf",
                TfidfVectorizer(
                    max_features=max_features,
                    ngram_range=ngram,
                    min_df=min_df,
                    max_df=max_df,
                    sublinear_tf=sublinear,
                    stop_words=None
                )
            ),
            ("classifier", classifier)
        ])

        start = time.time()

        pipeline.fit(X_train, y_train)

        predictions = pipeline.predict(X_val)

        elapsed = time.time() - start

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

        results.append({
            "algorithm": algorithm_name,
            "max_features": max_features,
            "ngram_range": str(ngram),
            "min_df": min_df,
            "max_df": max_df,
            "sublinear_tf": sublinear,
            "accuracy": accuracy,
            "macro_precision": macro_precision,
            "macro_recall": macro_recall,
            "macro_f1": macro_f1,
            "training_time": elapsed
        })

        print("Accuracy:", round(accuracy, 4))
        print("Macro F1:", round(macro_f1, 4))
        print("Time:", round(elapsed, 2), "seconds")


# ==========================================
# SAVE RESULTS
# ==========================================

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    by="macro_f1",
    ascending=False
)

output = RESULT_DIR / "tfidf_experiments.csv"

results_df.to_csv(output, index=False)

print("\n========== TOP 10 CONFIGURATIONS ==========")

print(
    results_df.head(10).to_string(index=False)
)

print("\nResults saved to:", output)
