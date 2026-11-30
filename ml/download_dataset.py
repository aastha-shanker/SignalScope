
import pandas as pd
import requests
import zipfile
import io
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Original Financial PhraseBank dataset archive
URL = (
    "https://huggingface.co/datasets/takala/"
    "financial_phrasebank/resolve/main/"
    "data/FinancialPhraseBank-v1.0.zip"
)

print("Downloading Financial PhraseBank...")

response = requests.get(URL, timeout=60)
response.raise_for_status()

print("Download successful!")

# Extract the original dataset
with zipfile.ZipFile(io.BytesIO(response.content)) as archive:

    files = archive.namelist()

    print("\nAvailable files:")
    for file in files:
        print(file)

    # Select the 75% agreement dataset
    target_file = next(
        (
            file for file in files
            if "Sentences_75Agree" in file
            and file.endswith(".txt")
        ),
        None
    )

    if target_file is None:
        raise FileNotFoundError(
            "75Agree dataset file not found in archive."
        )

    raw_text = archive.read(target_file).decode(
        "latin-1"
    )

# Parse sentences and labels
records = []

for line in raw_text.splitlines():

    parts = line.rsplit("@", 1)

    if len(parts) != 2:
        continue

    sentence, sentiment = parts

    records.append({
        "sentence": sentence.strip(),
        "label": sentiment.strip().lower()
    })

df = pd.DataFrame(records)

# Save dataset
output_path = OUTPUT_DIR / "financial_phrasebank.csv"

df.to_csv(output_path, index=False)

print("\nDataset downloaded successfully!")
print("Shape:", df.shape)
print("\nClass distribution:")
print(df["label"].value_counts())

print("\nFirst five rows:")
print(df.head())

print("\nSaved to:", output_path)
