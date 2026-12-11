from datetime import datetime
from typing import List, Dict, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=3, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=4, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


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
    status: str = Field(..., pattern="^(Accept|Minor Revision|Major Revision|Reject)$")
    reviewer_notes: Optional[str] = Field(default="", max_length=4000)