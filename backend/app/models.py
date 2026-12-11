from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base


class UserAccount(Base):
    __tablename__ = "user_accounts"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    role = Column(String(20), nullable=False, default="editor")  # "editor" | "author"
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Manuscript(Base):
    __tablename__ = "manuscripts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    author_name = Column(String(255), default="Unknown Author")
    author_email = Column(String(255), default="")
    owner_username = Column(String(120), index=True, nullable=False, default="editor")
    preset_id = Column(String(100), default="apa_sinta")
    status = Column(String(50), default="Minor Revision")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    rounds = relationship(
        "ReviewRound",
        back_populates="manuscript",
        cascade="all, delete-orphan",
        order_by="ReviewRound.round_number",
    )


class ReviewRound(Base):
    __tablename__ = "review_rounds"

    id = Column(Integer, primary_key=True, index=True)
    manuscript_id = Column(Integer, ForeignKey("manuscripts.id"), nullable=False)
    round_number = Column(Integer, default=1)
    filename = Column(String(255), nullable=False)
    readiness_score = Column(Integer, nullable=False)
    category_scores = Column(JSON, nullable=False)
    issues = Column(JSON, nullable=False)
    decision = Column(String(50), default="Minor Revision")
    reviewer_notes = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    manuscript = relationship("Manuscript", back_populates="rounds")