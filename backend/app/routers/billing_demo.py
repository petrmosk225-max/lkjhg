"""DEMO эндпоинт — позволяет вручную активировать премиум для текущего пользователя
(для проверки UI без реальной оплаты Lava.top). В продакшене этот файл нужно удалить."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.security import get_current_user
from app.services.rate_limit import limiter

router = APIRouter(prefix="/api/v1/billing", tags=["billing-demo"])


@router.post("/demo-activate", dependencies=[Depends(limiter(5, 60, "demo"))])
def demo_activate(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    user.role = "premium"
    base = user.premium_expires_at if user.premium_expires_at and user.premium_expires_at > datetime.utcnow() else datetime.utcnow()
    user.premium_expires_at = base + timedelta(days=30)
    db.commit()
    db.refresh(user)
    return {"ok": True, "role": user.role, "expires_at": user.premium_expires_at}
