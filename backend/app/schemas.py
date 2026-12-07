from datetime import datetime
from typing import List, Dict, Optional
from pydantic import BaseModel


class CustomPresetCreate(BaseModel):
    name: str
    publisher: str = "Universitas Pendidikan Indonesia (Custom OJS)"
    citation_style: str = "apa"  # "apa" или "ieee"
    abstract_min: int = 150
    abstract_max: int = 250
    keywords_min: int = 3
    keywords_max: int = 6
    title_max_words: int = 20
    required_font: Optional[str] = "Times New Roman"
    required_font_size_pt: Optional[int] = 12
    recency_years: int = 5
    recency_min_pct: int = 60
    require_doi: bool = True
    check_orcid_and_blind: bool = False


class AuditIssue(BaseModel):
    id: str
    category: str
    severity: str
    title: str
    detail: str
    suggestion_en: str
    suggestion_id: str


class ReviewRoundOut(BaseModel):
    id: int
    round_number: int
    filename: str
    readiness_score: int
    category_scores: Dict[str, int]
    issues: List[AuditIssue]
    decision: str
    reviewer_notes: str
    created_at: datetime

    class Config:
        from_attributes = True


class ManuscriptOut(BaseModel):
    id: int
    title: str
    author_name: str
    author_email: str
    preset_id: str
    status: str
    created_at: datetime
    rounds: List[ReviewRoundOut] = []

    class Config:
        from_attributes = True


class DecisionUpdate(BaseModel):
    status: str
    reviewer_notes: Optional[str] = ""