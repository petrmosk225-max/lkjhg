import hmac
import hashlib
import json
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.config import LAVA_SECRET_KEY, LAVA_SUBSCRIBE_URL
from app.security import get_current_user
from app.services.rate_limit import limiter

router = APIRouter(prefix="/api/v1", tags=["billing"])


@router.get("/billing/subscribe-url")
def subscribe_url(user: models.User = Depends(get_current_user)):
    return {"url": LAVA_SUBSCRIBE_URL, "price": 350, "currency": "RUB"}


def _verify_signature(raw_body: bytes, signature: str) -> bool:
    if not signature or not LAVA_SECRET_KEY:
        return False
    expected = hmac.new(LAVA_SECRET_KEY.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/lava", dependencies=[Depends(limiter(60, 60, "webhook"))])
async def lava_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_signature: str = Header(default=""),
    x_api_key: str = Header(default=""),
):
    raw = await request.body()

    # Принимаем валидный HMAC или совпадение API-ключа (Lava отправляет в разных вариациях)
    valid = _verify_signature(raw, x_signature) or (x_api_key and x_api_key == LAVA_SECRET_KEY)
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid signature")

    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    event = payload.get("event") or payload.get("status") or ""
    if event not in ("payment.success", "payment.succeeded", "success", "subscription.active"):
        return {"status": "ignored"}

    email = (
        payload.get("buyer", {}).get("email")
        if isinstance(payload.get("buyer"), dict)
        else payload.get("email") or payload.get("contract", {}).get("email") if isinstance(payload.get("contract"), dict) else None
    )
    if not email:
        raise HTTPException(status_code=400, detail="email отсутствует в payload")

    # service_role-операция: обновление статуса минуя клиентские проверки
    user = db.query(models.User).filter(models.User.email == email).first()
    if not user:
        # создаем заглушку — пользователь оплатил до регистрации
        user = models.User(email=email, hashed_password="!locked", role="premium")
        db.add(user)

    user.role = "premium"
    base = user.premium_expires_at if user.premium_expires_at and user.premium_expires_at > datetime.utcnow() else datetime.utcnow()
    user.premium_expires_at = base + timedelta(days=30)
    db.commit()
    return {"status": "ok"}
