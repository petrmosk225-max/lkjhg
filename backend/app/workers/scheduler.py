"""Фоновый планировщик. Раз в час парсит новые отзывы по всем компаниям.
Также раз в сутки отключает истекшие премиумы."""
import asyncio
from datetime import datetime
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app import models
from app.services.scraper import fetch_new_reviews
from app.services.groq_ai import groq_service

HOURLY_INTERVAL_SEC = 3600
DAILY_INTERVAL_SEC = 86400

_notifications: list[dict] = []  # in-memory "уведомления" пользователю


def get_notifications(user_id: int, clear: bool = False):
    res = [n for n in _notifications if n["user_id"] == user_id]
    if clear:
        _notifications[:] = [n for n in _notifications if n["user_id"] != user_id]
    return res


async def _hourly_job():
    while True:
        try:
            db: Session = SessionLocal()
            try:
                companies = db.query(models.Company).all()
                for c in companies:
                    new = fetch_new_reviews(c.platform, c.company_external_id or "unknown")
                    for nr in new:
                        sentiment = await groq_service.analyze_sentiment(nr["review_text"])
                        rev = models.Review(
                            company_id=c.id,
                            author_name=nr["author_name"],
                            rating=nr["rating"],
                            review_text=nr["review_text"],
                            publish_date=nr["publish_date"],
                            sentiment=sentiment,
                            is_answered=False,
                        )
                        db.add(rev)
                        _notifications.append({
                            "user_id": c.user_id,
                            "company_id": c.id,
                            "platform": c.platform,
                            "author": nr["author_name"],
                            "rating": nr["rating"],
                            "ts": datetime.utcnow().isoformat(),
                        })
                db.commit()
            finally:
                db.close()
        except Exception as e:
            print(f"[worker:hourly] {e}")
        await asyncio.sleep(HOURLY_INTERVAL_SEC)


async def _daily_premium_check():
    while True:
        try:
            db: Session = SessionLocal()
            try:
                users = db.query(models.User).filter(models.User.role == "premium").all()
                now = datetime.utcnow()
                for u in users:
                    if u.premium_expires_at and u.premium_expires_at < now:
                        u.role = "ordinary"
                db.commit()
            finally:
                db.close()
        except Exception as e:
            print(f"[worker:daily] {e}")
        await asyncio.sleep(DAILY_INTERVAL_SEC)


def start_background_tasks(loop: asyncio.AbstractEventLoop):
    loop.create_task(_hourly_job())
    loop.create_task(_daily_premium_check())
