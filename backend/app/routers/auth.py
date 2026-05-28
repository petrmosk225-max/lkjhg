from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..security import hash_password, verify_password, create_access_token, is_premium, get_current_user
from ..services.rate_limit import limiter

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _to_user_out(u: models.User) -> schemas.UserOut:
    return schemas.UserOut(
        id=u.id,
        email=u.email,
        role=u.role,
        premium_expires_at=u.premium_expires_at,
        is_premium=is_premium(u),
    )


@router.post("/register", response_model=schemas.Token, dependencies=[Depends(limiter(20, 60, "auth"))])
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(models.User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")
    user = models.User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role="ordinary",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id)})
    return schemas.Token(access_token=token, user=_to_user_out(user))


@router.post("/login", response_model=schemas.Token, dependencies=[Depends(limiter(30, 60, "auth"))])
def login(payload: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    token = create_access_token({"sub": str(user.id)})
    return schemas.Token(access_token=token, user=_to_user_out(user))


@router.get("/me", response_model=schemas.UserOut)
def me(current: models.User = Depends(get_current_user)):
    return _to_user_out(current)
