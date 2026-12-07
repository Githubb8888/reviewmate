from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base


class CustomPreset(Base):
    __tablename__ = "custom_presets"

    id = Column(String(100), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    publisher = Column(String(255), default="Custom OJS Journal")
    citation_style = Column(String(20), default="apa")  # apa | ieee
    citation_label = Column(String(150), default="APA 7th (Author, Year)")
    abstract_min = Column(Integer, default=150)
    abstract_max = Column(Integer, default=250)
    keywords_min = Column(Integer, default=3)
    keywords_max = Column(Integer, default=6)
    title_max_words = Column(Integer, default=20)
    required_font = Column(String(100), nullable=True)
    required_font_size_pt = Column(Integer, nullable=True)
    recency_years = Column(Integer, default=5)
    recency_min_pct = Column(Integer, default=60)
    require_doi = Column(Boolean, default=True)
    check_orcid_and_blind = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Manuscript(Base):
    __tablename__ = "manuscripts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    author_name = Column(String(255), default="Unknown Author")
    author_email = Column(String(255), default="")
    preset_id = Column(String(100), default="apa_sinta")
    status = Column(String(50), default="Minor Revision")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    rounds = relationship(
        "ReviewRound",
        back_populates="manuscript",
        cascade="all, delete-orphan",
        order_by="ReviewRound.round_number"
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