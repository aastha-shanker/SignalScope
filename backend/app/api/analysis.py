from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.dependencies import get_db
from app.core.rate_limit import rate_limit
from app.core.inference_limit import inference_capacity
from app.models.news import NewsArticle
from app.schemas.analysis import ArticleAnalysisRequest
from app.services.article_analysis_service import analyze_article
from app.services.article_extraction_service import ArticleExtractionError, extract_article

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])

@router.post("/article", dependencies=[Depends(rate_limit("analysis_article")), Depends(inference_capacity)])
def article_analysis(request: ArticleAnalysisRequest, db: Session = Depends(get_db)):
    try:
        if request.article_id:
            article = db.get(NewsArticle, request.article_id)
            if not article: raise HTTPException(status_code=404, detail="Article was not found.")
            # Existing records currently store headlines but no article body. Do
            # not scrape the URL here; use a legitimately stored body only when
            # a future schema/source provides one.
            content = getattr(article, "content", None)
            return analyze_article(article.headline, content or article.headline, headline_only=not bool(content))
        if request.url:
            extracted = extract_article(str(request.url))
            result = analyze_article(extracted.title, extracted.text)
            result["source_url"] = extracted.source_url
            result["extraction_partial"] = extracted.partial
            if extracted.partial:
                result["limitations"].insert(0, "Only the first portion of the extracted article could be analyzed.")
            return result
        text = request.text.strip()
        title = text[:100] + ("…" if len(text) > 100 else "")
        return analyze_article(title, text)
    except HTTPException: raise
    except (ValueError, ArticleExtractionError) as exc: raise HTTPException(status_code=422, detail=str(exc))
    except Exception: raise HTTPException(status_code=500, detail="Article analysis failed. Please try a shorter article or another source.")
