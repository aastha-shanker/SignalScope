
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "raw" / "financial_phrasebank.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed" / "eda"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load dataset
df = pd.read_csv(DATA_PATH)

sns.set_theme(style="whitegrid")

print("\n========== DATASET OVERVIEW ==========")

print("Shape:", df.shape)
print("\nColumns:", df.columns.tolist())

print("\nData types:")
print(df.dtypes)

print("\nDataset information:")
df.info()

# Missing values
print("\n========== MISSING VALUES ==========")
print(df.isnull().sum())

# Duplicate analysis
print("\n========== DUPLICATE ANALYSIS ==========")
print("Duplicate sentences:", df["sentence"].duplicated().sum())

# Sentiment distribution
print("\n========== SENTIMENT DISTRIBUTION ==========")
print(df["label"].value_counts())

print("\nPercentage distribution:")
print(df["label"].value_counts(normalize=True) * 100)

# Sentence length analysis
df["sentence_length"] = df["sentence"].astype(str).apply(
    lambda x: len(x.split())
)

print("\n========== SENTENCE LENGTH ==========")
print(df["sentence_length"].describe())

# Plot 1: Sentiment distribution
plt.figure(figsize=(8, 5))

sns.countplot(
    data=df,
    x="label",
    order=["negative", "neutral", "positive"]
)

plt.title("Financial PhraseBank Sentiment Distribution")
plt.xlabel("Sentiment")
plt.ylabel("Number of Sentences")
plt.tight_layout()

plt.savefig(OUTPUT_DIR / "sentiment_distribution.png")
plt.show()

# Plot 2: Sentence length distribution
plt.figure(figsize=(8, 5))

sns.histplot(
    data=df,
    x="sentence_length",
    bins=30,
    kde=True
)

plt.title("Sentence Length Distribution")
plt.xlabel("Number of Words")
plt.ylabel("Frequency")
plt.tight_layout()

plt.savefig(OUTPUT_DIR / "sentence_length_distribution.png")
plt.show()

# Plot 3: Sentence length by sentiment
plt.figure(figsize=(8, 5))

sns.boxplot(
    data=df,
    x="label",
    y="sentence_length",
    order=["negative", "neutral", "positive"]
)

plt.title("Sentence Length by Sentiment")
plt.xlabel("Sentiment")
plt.ylabel("Number of Words")
plt.tight_layout()

plt.savefig(OUTPUT_DIR / "sentence_length_by_sentiment.png")
plt.show()

print("\nEDA completed successfully!")
print("Charts saved in:", OUTPUT_DIR)
