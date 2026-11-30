
import joblib
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "models" / "sentiment_model.pkl"

model = joblib.load(MODEL_PATH)

test_sentences = [
    "The company's revenue increased significantly this quarter.",
    "The company reported a substantial decline in annual profits.",
    "The company announced its annual general meeting for next month.",
    "Operating costs increased due to higher raw material prices.",
    "The company achieved record-breaking sales and improved profitability.",
    "The company reported a sharp fall in quarterly revenue.",
    "Net profit increased by 25 percent compared to last year.",
    "The company is facing significant liquidity problems.",
    "The board approved the proposed annual financial statements.",
    "The company recorded higher losses during the financial year.",
    "Sales remained stable compared to the previous quarter.",
    "The company successfully reduced its operating expenses."
]

results = []

print("\n========== SIGNALSCOPE EXTENDED EVALUATION ==========\n")

for sentence in test_sentences:

    prediction = model.predict([sentence])[0]
    probabilities = model.predict_proba([sentence])[0]

    scores = dict(zip(model.classes_, probabilities))

    results.append({
        "sentence": sentence,
        "prediction": prediction,
        "confidence": max(probabilities),
        "negative": scores["negative"],
        "neutral": scores["neutral"],
        "positive": scores["positive"]
    })

    print("Sentence:", sentence)
    print("Prediction:", prediction)
    print("Confidence:", round(max(probabilities), 4))
    print("Scores:", {
        label: round(score, 4)
        for label, score in scores.items()
    })
    print("-" * 65)

# Save results
results_df = pd.DataFrame(results)

output_path = (
    PROJECT_ROOT / "data" / "processed" /
    "extended_evaluation.csv"
)

results_df.to_csv(output_path, index=False)

print("\nEvaluation completed!")
print("Results saved to:", output_path)
