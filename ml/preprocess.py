
import pandas as pd
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_PATH = PROJECT_ROOT / "data" / "raw" / "financial_phrasebank.csv"

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "financial_phrasebank_cleaned.csv"

print("Loading Financial PhraseBank...")

df = pd.read_csv(INPUT_PATH)

print("Original shape:", df.shape)

# Check required columns
required_columns = {"sentence", "label"}

if not required_columns.issubset(df.columns):
    raise ValueError("Required columns are missing!")

# Remove missing values
df = df.dropna(subset=["sentence", "label"]).copy()

# Normalize whitespace
df["sentence"] = df["sentence"].astype(str).apply(
    lambda x: re.sub(r"\s+", " ", x).strip()
)

# Normalize sentiment labels
df["label"] = df["label"].astype(str).str.lower().str.strip()

# Remove empty sentences
df = df[df["sentence"] != ""]

# Validate labels
valid_labels = {"positive", "negative", "neutral"}

invalid_labels = set(df["label"].unique()) - valid_labels

if invalid_labels:
    raise ValueError(f"Unexpected labels: {invalid_labels}")

# Remove duplicate sentences
before = len(df)

df = df.drop_duplicates(
    subset=["sentence"],
    keep="first"
).reset_index(drop=True)

duplicates_removed = before - len(df)

# Save cleaned dataset
df.to_csv(OUTPUT_PATH, index=False)

print("\n========== PREPROCESSING REPORT ==========")
print("Original rows:", before)
print("Duplicates removed:", duplicates_removed)
print("Final shape:", df.shape)

print("\nFinal class distribution:")
print(df["label"].value_counts())

print("\nSaved cleaned dataset to:", OUTPUT_PATH)
