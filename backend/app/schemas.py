from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    role: str
    premium_expires_at: Optional[datetime] = None
    is_premium: bool = False

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CompanyCreate(BaseModel):
    platform: str
    source_url: str


class CompanyOut(BaseModel):
    id: int
    platform: str
    source_url: str
    company_external_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ReviewCreate(BaseModel):
    company_id: int
    author_name: str
    rating: int = Field(ge=1, le=5)
    review_text: str


class ReviewOut(BaseModel):
    id: int
    company_id: int
    author_name: str
    rating: int
    review_text: str
    publish_date: datetime
    sentiment: Optional[str] = None
    ai_reply_text: Optional[str] = None
    is_answered: bool
    platform: Optional[str] = None

    class Config:
        from_attributes = True


class ReplyIn(BaseModel):
    reply_text: str


class SentimentStats(BaseModel):
    positive: int
    negative: int
    neutral: int


class ReportOut(BaseModel):
    report: str
