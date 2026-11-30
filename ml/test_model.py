
import joblib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MODEL_PATH = PROJECT_ROOT / "models" / "sentiment_model.pkl"

model = joblib.load(MODEL_PATH)

test_sentences = [
    "The company's revenue increased significantly this quarter.",
    "The company reported a substantial decline in annual profits.",
    "The company announced its annual general meeting for next month.",
    "Operating costs increased due to higher raw material prices.",
    "The company achieved record-breaking sales and improved profitability."
]

print("\n========== SIGNALSCOPE MODEL TEST ==========\n")

for sentence in test_sentences:
    prediction = model.predict([sentence])[0]
    probabilities = model.predict_proba([sentence])[0]

    print("Sentence:", sentence)
    print("Predicted sentiment:", prediction)

    print("Confidence scores:")
    for label, probability in zip(
        model.classes_, probabilities
    ):
        print(f"  {label}: {probability:.4f}")

    print("-" * 60)
