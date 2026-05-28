from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.security import get_current_user
from app.services.scraper import detect_platform_and_id, fetch_initial_reviews
from app.services.groq_ai import groq_service
from app.services.rate_limit import limiter

router = APIRouter(prefix="/api/v1/companies", tags=["companies"])


@router.get("", response_model=List[schemas.CompanyOut])
def list_companies(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return db.query(models.Company).filter(models.Company.user_id == user.id).order_by(models.Company.id.desc()).all()


@router.post("", response_model=schemas.CompanyOut, dependencies=[Depends(limiter(30, 60, "comp"))])
async def add_company(payload: schemas.CompanyCreate, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    info = detect_platform_and_id(payload.source_url)
    if not info:
        raise HTTPException(status_code=400, detail="Ссылка не распознана. Поддерживаются Яндекс.Карты, 2GIS, Google Maps, Ozon.")
    platform = payload.platform or info["platform"]
    company = models.Company(
        user_id=user.id,
        platform=platform,
        source_url=payload.source_url,
        company_external_id=info["external_id"],
    )
    db.add(company)
    db.commit()
    db.refresh(company)

    # Первичный сбор данных (демо-парсер)
    initial = fetch_initial_reviews(platform, info["external_id"])
    for r in initial:
        sentiment = await groq_service.analyze_sentiment(r["review_text"])
        db.add(models.Review(
            company_id=company.id,
            author_name=r["author_name"],
            rating=r["rating"],
            review_text=r["review_text"],
            publish_date=r["publish_date"],
            sentiment=sentiment,
            is_answered=False,
        ))
    db.commit()
    return company


@router.delete("/{company_id}")
def delete_company(company_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    c = db.query(models.Company).filter(models.Company.id == company_id, models.Company.user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Компания не найдена")
    db.delete(c)
    db.commit()
    return {"ok": True}
