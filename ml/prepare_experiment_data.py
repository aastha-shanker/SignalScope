
import pandas as pd
from pathlib import Path

from sklearn.model_selection import train_test_split

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "financial_phrasebank_cleaned.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "experiments"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("Loading cleaned Financial PhraseBank...")

df = pd.read_csv(DATA_PATH)

X = df["sentence"]
y = df["label"]

# First split: 70% training, 30% remaining
X_train, X_remaining, y_train, y_remaining = train_test_split(
    X,
    y,
    test_size=0.30,
    random_state=42,
    stratify=y
)

# Second split: 15% validation, 15% final test
X_val, X_test, y_val, y_test = train_test_split(
    X_remaining,
    y_remaining,
    test_size=0.50,
    random_state=42,
    stratify=y_remaining
)

# Save separate datasets
train_df = pd.DataFrame({
    "sentence": X_train,
    "label": y_train
})

val_df = pd.DataFrame({
    "sentence": X_val,
    "label": y_val
})

test_df = pd.DataFrame({
    "sentence": X_test,
    "label": y_test
})

train_df.to_csv(OUTPUT_DIR / "train.csv", index=False)
val_df.to_csv(OUTPUT_DIR / "validation.csv", index=False)
test_df.to_csv(OUTPUT_DIR / "test.csv", index=False)

print("\n========== EXPERIMENT DATA SPLIT ==========")

for name, dataset in [
    ("Training", train_df),
    ("Validation", val_df),
    ("Final Test", test_df)
]:
    print(f"\n{name} dataset:")
    print("Samples:", len(dataset))
    print(dataset["label"].value_counts())

print("\nAll datasets saved successfully!")
print("Output directory:", OUTPUT_DIR)
