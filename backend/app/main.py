
import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.core.database import engine
from app.api.sentiment import router as sentiment_router
from app.api.news import cron_router, router as news_router
from app.api.analysis import router as analysis_router
import app.models
from contextlib import asynccontextmanager
from app.services.scheduler_service import start_scheduler, stop_scheduler
from app.core.security import configured_cors_origins, hsts_enabled, production_docs_enabled, production_mode

logger = logging.getLogger(__name__)
# Prevent API request URLs containing secrets from appearing in logs
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()
    
docs_enabled = not production_mode() or production_docs_enabled()

app = FastAPI(
    title="SignalScope API",
    description="AI-Powered Financial Market Intelligence Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
)
app.include_router(sentiment_router)
app.include_router(news_router)
app.include_router(cron_router)
app.include_router(analysis_router)

# Allow our React frontend to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=configured_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    # This API does not serve the Vite frontend, so this CSP cannot block its assets.
    response.headers.setdefault("Content-Security-Policy", "default-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    if hsts_enabled():
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "SignalScope",
        "message": "Backend is running successfully!"
    }

@app.get("/api/db-health")
def database_health():
    if production_mode():
        raise HTTPException(status_code=404, detail="Not found.")
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            return {
                "status": "connected",
                "database_response": result.scalar()
            }
    except Exception:
        logger.error("Database health check failed")
        return {
            "status": "error",
            "message": "Database unavailable."
        }
