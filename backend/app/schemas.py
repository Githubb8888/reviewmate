from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel


class AuditIssue(BaseModel):
    id: str
    category: str          # metadata | structure | layout | citations
    severity: str          # critical | warning | passed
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