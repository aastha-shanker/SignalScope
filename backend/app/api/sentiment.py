
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.core.inference_limit import inference_capacity
from app.core.rate_limit import rate_limit
from app.schemas.sentiment import (
    SentimentRequest,
    SentimentResponse,
    ArticleSentimentRequest,
    ArticleSentimentResponse,
)
from app.services.finbert_service import finbert_service


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/sentiment", tags=["Sentiment"])



@router.post(
    "/predict",
    response_model=SentimentResponse,
    dependencies=[Depends(rate_limit("sentiment_predict")), Depends(inference_capacity)],
)
def predict_sentiment(request: SentimentRequest):
    try:
        result = finbert_service.predict(request.text)
        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        if isinstance(status_code, int) and 400 <= status_code < 600:
            logger.error("Sentiment prediction upstream error (status=%s): %s", status_code, exc)
            raise HTTPException(status_code=status_code, detail=str(exc))
        logger.exception("Sentiment prediction failed unexpectedly")
        raise HTTPException(
            status_code=500,
            detail="Sentiment prediction failed."
        )



@router.post(
    "/analyze-article",
    response_model=ArticleSentimentResponse,
    dependencies=[Depends(rate_limit("sentiment_analyze_article")), Depends(inference_capacity)],
)
def analyze_article(request: ArticleSentimentRequest):
    try:
        result = finbert_service.predict(request.headline)
        scores = result["scores"]
        return ArticleSentimentResponse(
            article_id=None,
            headline=request.headline,
            source=request.source,
            article_url=str(request.article_url),
            related_ticker=request.related_ticker.upper() if request.related_ticker else None,
            sentiment=result["sentiment"],
            confidence=float(result["confidence"]),
            scores={
                key: float(value)
                for key, value in scores.items()
            }
        )

    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        if isinstance(status_code, int) and 400 <= status_code < 600:
            logger.error("Article sentiment upstream error (status=%s): %s", status_code, exc)
            raise HTTPException(status_code=status_code, detail=str(exc))
        logger.exception("Article sentiment analysis failed unexpectedly")
        raise HTTPException(
            status_code=500,
            detail="Article analysis failed."
        )
