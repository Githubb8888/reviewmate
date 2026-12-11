import hashlib
import hmac
import os
import re
from urllib.parse import parse_qs, urlencode
from typing import List, Optional

from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import engine, Base, get_db
from app import models, schemas
from app.services.docx_auditor import audit_docx
from app.services.presets import PRESETS
from app.services.citation_checker import (
    list_available_csl_styles,
    format_reference_example,
)

Base.metadata.create_all(bind=engine)

AUTH_SECRET = os.getenv("AUTH_SECRET", "reviewmate-change-this-secret-in-env")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "15")) * 1024 * 1024

app = FastAPI(title="ReviewMate Editorial Preflight API", version="2.2.1")


def _hash_password(password: str, salt: str = "reviewmate_salt") -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    actual_hex = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(actual_hex, expected_hex)


def _issue_token(username: str, role: str) -> str:
    payload = f"{username}:{role}"
    sig = hmac.new(AUTH_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{username}|{role}|{sig}"


def _parse_token(token: str) -> Optional[dict]:
    parts = token.split("|")
    if len(parts) != 3:
        return None
    username, role, sig = parts
    if role not in ("editor", "author") or not username:
        return None
    expected_sig = hmac.new(AUTH_SECRET.encode("utf-8"), f"{username}:{role}".encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    return {"username": username, "role": role}


def _seed_default_users(db: Session):
    defaults = [
        ("editor", os.getenv("DEMO_EDITOR_PASS", "editor123"), "editor"),
        ("author", os.getenv("DEMO_AUTHOR_PASS", "author123"), "author"),
    ]
    for uname, pwd, role in defaults:
        existing = db.query(models.UserAccount).filter(models.UserAccount.username == uname).first()
        if not existing:
            db.add(
                models.UserAccount(
                    username=uname,
                    role=role,
                    password_hash=_hash_password(pwd),
                )
            )
    db.commit()


try:
    with next(get_db()) as _db:
        _seed_default_users(_db)
except Exception:
    pass


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        user = _parse_token(token)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid authentication token.")
        return user
    if os.getenv("STRICT_AUTH", "false").lower() == "true":
        raise HTTPException(status_code=401, detail="Authentication token required.")
    return {"username": "guest_editor", "role": "editor"}


def require_role(allowed_roles: List[str]):
    def _checker(user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="Access denied for current user role.",
            )
        return user
    return _checker


def _sanitize_filename(raw_name: Optional[str]) -> str:
    safe_base = os.path.basename(raw_name or "manuscript.docx")
    safe_base = re.sub(r"[^A-Za-z0-9._-]", "_", safe_base)
    return safe_base[:200] or "manuscript.docx"


def _sanitize_csl_filename(csl_file: Optional[str]) -> Optional[str]:
    if not csl_file:
        return None
    cleaned = csl_file.strip()
    safe_name = os.path.basename(cleaned)
    if safe_name != cleaned or not safe_name.lower().endswith(".csl"):
        raise HTTPException(status_code=400, detail="Invalid CSL style filename.")
    return safe_name


@app.post("/api/auth/login", response_model=schemas.TokenResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    _seed_default_users(db)
    user = db.query(models.UserAccount).filter(models.UserAccount.username == payload.username.strip()).first()
    if not user or not _verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    token = _issue_token(user.username, user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user.username,
        "role": user.role,
    }


@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    return user


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute("SELECT 1")
        return {"status": "ok", "database": "Neon Cloud PostgreSQL"}
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable.")


@app.get("/api/presets")
def list_presets():
    return list(PRESETS.values())


@app.get("/api/csl-styles")
def get_csl_styles():
    return list_available_csl_styles()


@app.get("/api/csl-preview")
def preview_csl_style(filename: str = Query(..., min_length=1, max_length=255)):
    safe_name = _sanitize_csl_filename(filename)
    return {
        "filename": safe_name,
        "example": format_reference_example(safe_name),
    }


@app.post("/api/audit", response_model=schemas.ManuscriptOut)
async def upload_and_audit(
    file: UploadFile = File(...),
    preset_id: str = Form("jurnal_pencerahan"),
    csl_file: str | None = Form(None),
    manuscript_id: int | None = Form(None),
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role(["editor", "author"])),
):
    safe_filename = _sanitize_filename(file.filename)
    if not safe_filename.lower().endswith((".docx", ".pdf")):
        raise HTTPException(
            status_code=400,
            detail="Only Microsoft Word (.docx) and PDF (.pdf) files are supported.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds size limit.")

    safe_csl = _sanitize_csl_filename(csl_file)

    try:
        result = audit_docx(content, safe_filename, preset_id, safe_csl)
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))
    except Exception:
        raise HTTPException(status_code=400, detail="Unable to parse manuscript file.")

    try:
        manuscript = None
        if manuscript_id is not None:
            manuscript = (
                db.query(models.Manuscript)
                .filter(models.Manuscript.id == manuscript_id)
                .first()
            )
            if not manuscript:
                raise HTTPException(status_code=404, detail="Target manuscript not found.")

        if not manuscript:
            manuscript = (
                db.query(models.Manuscript)
                .filter(models.Manuscript.title == result["title"])
                .first()
            )

        if not manuscript:
            manuscript = models.Manuscript(
                title=result["title"],
                author_name=result["author_name"],
                author_email=result["author_email"],
                preset_id=preset_id,
                status=result["decision"],
            )
            db.add(manuscript)
            db.commit()
            db.refresh(manuscript)
            next_round = 1
        else:
            next_round = len(manuscript.rounds) + 1
            manuscript.status = result["decision"]
            manuscript.preset_id = preset_id
            if result["author_email"]:
                manuscript.author_email = result["author_email"]

        review_round = models.ReviewRound(
            manuscript_id=manuscript.id,
            round_number=next_round,
            filename=safe_filename,
            readiness_score=result["readiness_score"],
            category_scores=result["category_scores"],
            issues=result["issues"],
            decision=result["decision"],
        )
        db.add(review_round)
        db.commit()
        db.refresh(manuscript)
        return manuscript
    except HTTPException:
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to save manuscript audit.")


@app.get("/api/manuscripts", response_model=List[schemas.ManuscriptOut])
def get_manuscripts(
    response: Response,
    page: int = Query(default=1, ge=1, le=1000),
    page_size: int = Query(default=20, ge=1, le=100),
    include_rounds: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    try:
        total = db.query(models.Manuscript).count()
        offset = (page - 1) * page_size
        items = (
            db.query(models.Manuscript)
            .order_by(models.Manuscript.id.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )
        if not include_rounds:
            for item in items:
                item.rounds = []

        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
        return items
    except SQLAlchemyError:
        raise HTTPException(status_code=500, detail="Failed to load manuscripts.")

@app.patch("/api/manuscripts/{manuscript_id}", response_model=schemas.ManuscriptOut)
def update_manuscript_decision(
    manuscript_id: int,
    payload: schemas.DecisionUpdate,
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role(["editor"])),
):
    manuscript = (
        db.query(models.Manuscript)
        .filter(models.Manuscript.id == manuscript_id)
        .first()
    )
    if not manuscript:
        raise HTTPException(status_code=404, detail="Manuscript record not found.")

    try:
        manuscript.status = payload.status
        if manuscript.rounds:
            latest_round = manuscript.rounds[-1]
            latest_round.decision = payload.status
            latest_round.reviewer_notes = (payload.reviewer_notes or "").strip()

        db.commit()
        db.refresh(manuscript)
        return manuscript
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to update decision.")


@app.delete("/api/manuscripts/{manuscript_id}")
def delete_manuscript(
    manuscript_id: int,
    db: Session = Depends(get_db),
    _user: dict = Depends(require_role(["editor"])),
):
    manuscript = (
        db.query(models.Manuscript)
        .filter(models.Manuscript.id == manuscript_id)
        .first()
    )
    if not manuscript:
        raise HTTPException(status_code=404, detail="Manuscript record not found.")
    try:
        db.delete(manuscript)
        db.commit()
        return {"deleted": True}
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to delete manuscript.")

from sqlalchemy import text
# ...
@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "Neon Cloud PostgreSQL"}
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable.")

class NormalizeApiPrefixMiddleware:
    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            qs = scope.get("query_string", b"").decode("utf-8", errors="ignore")
            params = parse_qs(qs, keep_blank_values=True)
            if "__path" in params:
                raw_target = params.pop("__path")[0]
                scope["query_string"] = urlencode(params, doseq=True).encode("utf-8")
                path = "/" + raw_target.lstrip("/")
            else:
                path = scope.get("path", "")

            scope["root_path"] = ""
            if (
                path
                and path not in ("/", "/docs", "/openapi.json")
                and not path.startswith("/api/")
                and path != "/api"
            ):
                path = "/api" + (path if path.startswith("/") else "/" + path)
            scope["path"] = path
        await self.asgi_app(scope, receive, send)


app.add_middleware(NormalizeApiPrefixMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)