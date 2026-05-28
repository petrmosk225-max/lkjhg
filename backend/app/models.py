from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), default="ordinary", nullable=False)  # ordinary | premium | service_role
    premium_expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    companies = relationship("Company", back_populates="owner", cascade="all,delete")


class Company(Base):
    __tablename__ = "companies"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    platform = Column(String(64), nullable=False)
    source_url = Column(String(1024), nullable=False)
    company_external_id = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    owner = relationship("User", back_populates="companies")
    reviews = relationship("Review", back_populates="company", cascade="all,delete")


class Review(Base):
    __tablename__ = "reviews"
    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)
    author_name = Column(String(255), nullable=False)
    rating = Column(Integer, nullable=False)  # 1..5
    review_text = Column(Text, nullable=False)
    publish_date = Column(DateTime, default=datetime.utcnow)
    sentiment = Column(String(16), nullable=True)  # positive | negative | neutral
    ai_reply_text = Column(Text, nullable=True)
    is_answered = Column(Boolean, default=False)

    company = relationship("Company", back_populates="reviews")
