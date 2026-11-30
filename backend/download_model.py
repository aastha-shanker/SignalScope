import os
from pathlib import Path
from huggingface_hub import snapshot_download

REPO_ID = "Aastha1506/signalscope-finbert"
MODEL_DIR = Path(os.getenv("FINBERT_MODEL_PATH", "/data/finbert"))
HF_TOKEN = os.getenv("HF_TOKEN")

if not HF_TOKEN:
    raise RuntimeError("HF_TOKEN environment variable is missing.")

MODEL_DIR.mkdir(parents=True, exist_ok=True)

print(f"Downloading FinBERT into {MODEL_DIR}...")

snapshot_download(
    repo_id=REPO_ID,
    revision="74c29d788bceee6182fb69d6be0a78113192caf1",
    local_dir=str(MODEL_DIR),
    token=HF_TOKEN,
    allow_patterns=[
        "model.safetensors",
        "config.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "vocab.txt",
    ],
)

print("FinBERT model download completed.")
