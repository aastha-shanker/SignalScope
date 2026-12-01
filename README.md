# SignalScope — Financial News Intelligence & Sentiment Analysis

**SignalScope** is a financial news intelligence platform that collects financial news, identifies market-relevant articles, and analyzes their sentiment using Natural Language Processing (NLP).

The project explores how different NLP approaches can be applied to financial text, progressing from traditional machine learning techniques such as TF-IDF with Logistic Regression and Support Vector Machines (SVM) to domain-specific transformer models such as **FinBERT**.

The goal is to turn large volumes of financial news into structured, interpretable sentiment insights.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [NLP Experiments and Model Selection](#nlp-experiments-and-model-selection)
- [Why FinBERT?](#why-finbert)
- [News Ingestion Pipeline](#news-ingestion-pipeline)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [API Overview](#api-overview)
- [Security and Reliability](#security-and-reliability)
- [Limitations and Future Improvements](#limitations-and-future-improvements)

---

## Overview

Financial markets are influenced by a continuous stream of information: company announcements, economic developments, market reports, and breaking news.

Manually reviewing this information is time-consuming. SignalScope aims to simplify the process by combining automated news collection, financial relevance filtering, and sentiment analysis.

The application follows a pipeline:

1. Collect financial news from an external news provider.
2. Identify articles relevant to financial markets.
3. Process and normalize article content.
4. Apply FinBERT to classify financial sentiment.
5. Store news articles and sentiment results.
6. Present the processed information through a web interface.

---

## Key Features

### 1. Financial News Aggregation

- Fetches financial news using the Marketaux API.
- Supports symbol-targeted news retrieval.
- Automatically collects news through a scheduled ingestion process.
- Stores processed articles in a PostgreSQL database.

### 2. Financial News Relevance Classification

Not every article returned by a news provider is useful for market analysis.

SignalScope includes a relevance-filtering service that evaluates incoming articles using financial keywords and scoring rules.

Articles that do not meet the configured relevance threshold are filtered out before sentiment inference and persistence.

This helps reduce irrelevant content and unnecessary model computation.

### 3. FinBERT Sentiment Analysis

SignalScope uses FinBERT, a transformer model designed for financial text.

It classifies financial text into three sentiment categories:

- Positive
- Negative
- Neutral

The model is used to analyze financial news rather than relying exclusively on general-purpose sentiment analysis.

### 4. Article Analysis

Users can submit article content for sentiment analysis.

The backend also supports extracting readable content from supported article URLs. URL extraction depends on publisher accessibility; some websites may block automated requests or require JavaScript rendering.

### 5. Automated News Updates

- The backend scheduler initiates news ingestion after application startup.
- Subsequent ingestion runs are scheduled hourly.
- The frontend retrieves news independently and periodically refreshes its displayed data.
- Refreshing the frontend does not trigger a new Marketaux ingestion request.

This separation helps avoid unnecessary external API usage.

### 6. Persistent Storage

PostgreSQL stores the collected news articles and associated sentiment results.

SQLAlchemy is used for database interaction, while Alembic provides database migration management.

---

## System Architecture

SignalScope follows a frontend-backend architecture.

```text
                 Marketaux News API
                         |
                         v
               Scheduled News Ingestion
                         |
                         v
              Financial Relevance Filter
                         |
                         v
                 Article Processing
                         |
                         v
                  FinBERT Model
                         |
                         v
                 Sentiment Results
                         |
                         v
                  PostgreSQL DB
                         |
                         v
                    FastAPI
                         |
                         v
                  React Frontend
                         |
                         v
                    User Interface
```

### Frontend

The frontend communicates with the backend through REST API endpoints using a shared Axios client.

### Backend

The FastAPI backend handles:

- News retrieval
- Article processing
- Financial relevance classification
- Sentiment inference
- Database operations
- Scheduled ingestion

### Machine Learning Layer

The ML layer contains the financial sentiment model and the services responsible for preprocessing and inference.

---

## NLP Experiments and Model Selection

An important part of SignalScope was exploring different approaches to financial sentiment classification.

Rather than immediately choosing a transformer model, the project considers traditional machine learning approaches as baseline methods.

### Experiment 1: TF-IDF + Logistic Regression

TF-IDF (Term Frequency–Inverse Document Frequency) converts text into numerical feature vectors based on word importance.

These vectors can then be used by a Logistic Regression classifier to predict sentiment.

**Why this approach?**

- Computationally efficient.
- Simple to implement and interpret.
- Provides a useful traditional ML baseline.
- Helps evaluate how much information can be captured through word-level features.

### Experiment 2: TF-IDF + Support Vector Machine (SVM)

Support Vector Machines are commonly used for text classification.

With TF-IDF features, an SVM classifier learns decision boundaries that separate sentiment categories.

**Why this approach?**

- Effective for high-dimensional text features.
- Suitable for sparse TF-IDF representations.
- Provides another traditional ML baseline for comparison.

### Experiment 3: FinBERT

FinBERT is a BERT-based transformer model adapted to financial language.

Unlike traditional TF-IDF approaches, transformer models use contextual representations of text.

This allows the model to consider how words are used in context rather than relying only on their individual frequency.

### Model Comparison

| Approach | Feature Representation | Classifier |
|---|---|---|
| Logistic Regression | TF-IDF | Logistic Regression |
| SVM | TF-IDF | Support Vector Machine |
| FinBERT | Contextual transformer representations | Fine-tuned transformer classifier |

The experiments provide a comparison between traditional text-classification methods and a domain-specific transformer approach.

*Note: Add measured accuracy, precision, recall, F1-score, dataset details, and confusion matrices here once the experimental results have been verified. No performance figures are assumed in this report.*

---

## Why FinBERT?

Financial language has characteristics that make sentiment analysis particularly challenging.

A word that appears negative in ordinary conversation may have a different meaning in a financial context.

For example:

- "The company reported a loss." — potentially negative financial sentiment.
- "The company reduced its debt." — potentially positive financial sentiment.
- "The stock remained unchanged." — potentially neutral financial sentiment.

Traditional TF-IDF models primarily represent text through word importance. They do not inherently understand contextual relationships between words.

FinBERT offers several advantages:

1. **Financial domain adaptation:** It is designed for financial language and terminology.
2. **Contextual understanding:** It considers surrounding words when representing text.
3. **Three-class sentiment output:** It supports positive, negative, and neutral sentiment classification.
4. **Pretrained knowledge:** It builds on representations learned during transformer pretraining and financial-domain adaptation.

For these reasons, FinBERT was selected as the sentiment-analysis model for the application's financial news pipeline.

---

## News Ingestion Pipeline

The ingestion pipeline is responsible for collecting, processing, filtering, and storing financial news.

### Pipeline Steps

**Step 1 — Fetch News**

The backend retrieves news from Marketaux.

**Step 2 — Relevance Filtering**

Incoming articles are evaluated by the financial relevance service.

**Step 3 — Article Normalization**

Relevant articles are normalized into a consistent internal representation.

**Step 4 — Sentiment Inference**

FinBERT analyzes the article text and generates sentiment predictions.

**Step 5 — Persistence**

The article and its associated sentiment result are stored in PostgreSQL.

**Step 6 — API Delivery**

The frontend retrieves the stored information through FastAPI endpoints.

### Scheduling

The ingestion process runs through APScheduler.

- Initial ingestion is delayed briefly after startup.
- Subsequent ingestion runs occur hourly.
- Frontend polling is separate from backend ingestion.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Machine Learning (Backend Inference) | FinBERT (`ProsusAI/finbert` via Hugging Face Inference API) |
| Offline ML Experiments | PyTorch, Hugging Face Transformers, TF-IDF, Logistic Regression, SVM |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Scheduling | APScheduler |
| HTTP Client | Axios, HTTPX |
| News Provider | Marketaux |

---

## Project Structure

```text
SignalScope/
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── .env.example
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── services/
│   │   └── ...
│   ├── alembic/
│   ├── requirements.txt
│   └── .env.example
│
├── README.md
└── ...
```

*The structure above is a high-level representation. Refer to the actual repository for the complete directory layout.*

---

## Getting Started

### Prerequisites

Install the following:

- Python 3.11
- Node.js and npm
- PostgreSQL
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/SignalScope.git
cd SignalScope
```

### 2. Backend Setup

Open a terminal in the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the backend environment variables using the provided `.env.example` file.

Ensure PostgreSQL is running and the database configuration is correct.

Run the backend:

```bash
uvicorn app.main:app --reload
```

The API should be available at:

```text
http://localhost:8000
```

API documentation during development:

```text
http://localhost:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Configure the frontend environment variables if required.

Start the development server:

```bash
npm run dev
```

Open the local URL printed by Vite in your terminal.

---

## Environment Variables

Do not commit actual credentials or secret keys.

### Backend

Configure the variables listed in:

```text
backend/.env.example
```

These include the database connection (`DATABASE_URL` with `postgresql+psycopg://`), Marketaux API credentials (`MARKETAUX_API_TOKEN`), Hugging Face Inference API token (`HF_TOKEN`), scheduler controls (`ENABLE_SCHEDULER`, `CRON_SECRET`), and backend security settings.

### Vercel Deployment (Backend)

The `backend/vercel.json` configuration deploys the FastAPI application as a Python serverless function without PyTorch or local model weights:

- Set `FINBERT_API_URL`, `DATABASE_URL`, `MARKETAUX_API_TOKEN`, `CORS_ALLOWED_ORIGINS`, `APP_ENV=production`, `ENABLE_SCHEDULER=false`, and `CRON_SECRET` in Vercel Project Environment Variables.
- In-process `APScheduler` is disabled by default in production/Vercel; configure an external scheduler (such as `cron-job.org`) to call `POST https://<your-backend-domain>/api/cron/ingest` hourly (`0 * * * *`) with `Authorization: Bearer <CRON_SECRET>`.

### Frontend

The frontend uses:

```text
frontend/.env.example
```

The API base URL is configured through:

```env
VITE_API_BASE_URL=http://localhost:8000/api
```

For production, replace this value with the deployed backend API URL.

---

## API Overview

The backend exposes REST endpoints for the application's main functionality.

| Endpoint | Purpose |
|---|---|
| `/api/news` | Retrieve stored financial news |
| `/api/news/status` | Retrieve ingestion status information |
| `/api/cron/ingest` | Protected cron ingestion endpoint (`CRON_SECRET`) |
| `/api/sentiment/analyze-article` | Analyze submitted article content |
| `/api/analysis` | Access article analysis functionality |

For the complete and current endpoint definitions, refer to the FastAPI application and its development API documentation.

---

## Security and Reliability

Security and reliability have been considered throughout backend development.

Implemented measures include:

- Environment-based configuration for secrets and credentials.
- Explicit CORS origin configuration.
- Request validation for API inputs.
- Rate limiting for computationally expensive endpoints.
- Validation of external article URLs.
- Restricted production API documentation.
- Database connection pooling and health handling.
- Alembic-based database migration management.
- Controlled FinBERT inference concurrency.
- Local model loading in production rather than depending on arbitrary remote model revisions.

The application is designed to run the scheduled ingestion process in a single backend worker to avoid duplicate scheduler execution.

---

## Limitations and Future Improvements

SignalScope is an evolving project. Some current limitations and possible improvements include:

- Financial relevance classification currently relies on keyword-based scoring and can be improved with a trained classifier.
- Article extraction depends on publisher accessibility and may fail for websites with bot protection or JavaScript-only content.
- Sentiment classification does not directly predict stock prices or guarantee market movement.
- More extensive evaluation across financial datasets is needed to quantify model performance.
- Additional financial data sources could improve coverage.
- Future versions could explore entity-level sentiment, trend analysis, and historical sentiment comparisons.

---

## Project Goal

SignalScope explores the intersection of:

- Natural Language Processing
- Financial text classification
- Transformer-based models
- Backend engineering
- Automated data pipelines
- Full-stack application development

It aims to demonstrate how NLP models can be integrated into a practical software system rather than remaining isolated machine learning experiments.

---

**Built as a financial news intelligence project exploring traditional NLP baselines and domain-specific transformer-based sentiment analysis.**