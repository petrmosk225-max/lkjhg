from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app import models, schemas
from app.database import get_db
from app.security import get_current_user, is_premium, require_premium
from app.services.groq_ai import groq_service
from app.services.rate_limit import limiter

router = APIRouter(prefix="/api/v1/reviews", tags=["reviews"])


def _serialize(r: models.Review, platform: str) -> dict:
    return {
        "id": r.id,
        "company_id": r.company_id,
        "author_name": r.author_name,
        "rating": r.rating,
        "review_text": r.review_text,
        "publish_date": r.publish_date,
        "sentiment": r.sentiment,
        "ai_reply_text": r.ai_reply_text,
        "is_answered": r.is_answered,
        "platform": platform,
    }


@router.get("", response_model=List[schemas.ReviewOut])
def list_reviews(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
    platform: Optional[str] = None,
    min_rating: Optional[int] = Query(None, ge=1, le=5),
    max_rating: Optional[int] = Query(None, ge=1, le=5),
    sort: str = "new",  # new | rating_desc | rating_asc
):
    q = (
        db.query(models.Review, models.Company.platform)
        .join(models.Company, models.Review.company_id == models.Company.id)
        .filter(models.Company.user_id == user.id)
    )
    if platform:
        q = q.filter(models.Company.platform == platform)
    if min_rating is not None:
        q = q.filter(models.Review.rating >= min_rating)
    if max_rating is not None:
        q = q.filter(models.Review.rating <= max_rating)

    if sort == "rating_desc":
        q = q.order_by(models.Review.rating.desc(), models.Review.publish_date.desc())
    elif sort == "rating_asc":
        q = q.order_by(models.Review.rating.asc(), models.Review.publish_date.desc())
    else:
        q = q.order_by(models.Review.publish_date.desc())

    result = []
    for review, pf in q.limit(500).all():
        result.append(_serialize(review, pf))
    return result


@router.post("/{review_id}/reply", dependencies=[Depends(limiter(60, 60, "reply"))])
def reply_to_review(review_id: int, payload: schemas.ReplyIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    review = (
        db.query(models.Review)
        .join(models.Company, models.Review.company_id == models.Company.id)
        .filter(models.Review.id == review_id, models.Company.user_id == user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    review.ai_reply_text = payload.reply_text
    review.is_answered = True
    db.commit()
    return {"ok": True, "reply": payload.reply_text}


@router.post("/{review_id}/generate-reply", dependencies=[Depends(limiter(20, 60, "ai"))])
async def generate_reply(review_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    review = (
        db.query(models.Review)
        .join(models.Company, models.Review.company_id == models.Company.id)
        .filter(models.Review.id == review_id, models.Company.user_id == user.id)
        .first()
    )
    if not review:
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    reply = await groq_service.generate_reply(review.author_name, review.rating, review.review_text, email=user.email)
    return {"reply": reply}


@router.get("/analytics/sentiment", response_model=schemas.SentimentStats)
def sentiment_stats(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Доступно всем — для отображения базового графика. Углубленная аналитика — премиум."""
    month_ago = datetime.utcnow() - timedelta(days=30)
    rows = (
        db.query(models.Review.sentiment, func.count(models.Review.id))
        .join(models.Company, models.Review.company_id == models.Company.id)
        .filter(models.Company.user_id == user.id, models.Review.publish_date >= month_ago)
        .group_by(models.Review.sentiment)
        .all()
    )
    stats = {"positive": 0, "negative": 0, "neutral": 0}
    for s, c in rows:
        if s in stats:
            stats[s] = int(c)
    return stats


@router.get("/analytics/rating-timeseries")
def rating_timeseries(days: int = 30, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Средняя оценка по дням."""
    days = max(7, min(90, days))
    start = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(
            func.date(models.Review.publish_date).label("d"),
            func.avg(models.Review.rating).label("avg_r"),
            func.count(models.Review.id).label("cnt"),
        )
        .join(models.Company, models.Review.company_id == models.Company.id)
        .filter(models.Company.user_id == user.id, models.Review.publish_date >= start)
        .group_by("d")
        .order_by("d")
        .all()
    )
    return [{"date": str(d), "avg_rating": round(float(a or 0), 2), "count": int(c)} for d, a, c in rows]


@router.post("/analytics/complaints-report", response_model=schemas.ReportOut)
async def complaints_report(db: Session = Depends(get_db), user: models.User = Depends(require_premium)):
    month_ago = datetime.utcnow() - timedelta(days=30)
    rows = (
        db.query(models.Review.review_text)
        .join(models.Company, models.Review.company_id == models.Company.id)
        .filter(
            models.Company.user_id == user.id,
            models.Review.sentiment == "negative",
            models.Review.publish_date >= month_ago,
        )
        .limit(80)
        .all()
    )
    texts = [r[0] for r in rows]
    report = await groq_service.summarize_complaints(texts)
    return schemas.ReportOut(report=report)
