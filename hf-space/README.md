---
title: SignalScope FinBERT
emoji: 📈
colorFrom: cyan
colorTo: slate
sdk: docker
app_port: 7860
pinned: false
---

# SignalScope FinBERT Inference Space

Lightweight FastAPI + Docker service hosting `ProsusAI/finbert` on Hugging Face Spaces (CPU Basic, 16 GB RAM).

## Endpoints

- `GET /health`
- `POST /predict` — `{"text": "..."}`
- `POST /predict-batch` — `{"texts": ["...", "..."]}`

## Deployment

1. Create a new **Docker** Space on Hugging Face (`CPU basic - 2 vCPU · 16 GB`).
2. Upload the files in `hf-space/` (`Dockerfile`, `requirements.txt`, `app.py`, `README.md`) to the Space repository.
3. Wait for the Space build to complete and verify `GET https://<your-space>.hf.space/health` returns `{"status": "healthy", "model": "ProsusAI/finbert"}`.
4. Set `FINBERT_API_URL=https://<your-space>.hf.space` in `backend/.env` and Vercel Project Environment Variables.
