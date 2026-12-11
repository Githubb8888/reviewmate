import hashlib
import hmac
import io
import os
import re
import zipfile
from urllib.parse import parse_qs, urlencode
from typing import Dict, List, Optional

from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Header, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pypdf import PdfReader
from docx import Document
from sqlalchemy import text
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

with engine.begin() as conn:
    conn.execute(
        text(
            "ALTER TABLE manuscripts ADD COLUMN IF NOT EXISTS owner_username VARCHAR(120) NOT NULL DEFAULT 'editor'"
        )
    )

AUTH_SECRET = os.getenv("AUTH_SECRET", "reviewmate-editor-secret-change-in-env")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "15")) * 1024 * 1024

app = FastAPI(title="ReviewMate Editorial Preflight API", version="2.5.0")


def _get_configured_editors() -> Dict[str, str]:
    raw = os.getenv("EDITOR_USERS", "").strip()
    editors: Dict[str, str] = {}
    if raw:
        for pair in raw.split(","):
            if ":" in pair:
                uname, pwd = pair.split(":", 1)
                uname = uname.strip()
                pwd = pwd.strip()
                if uname and pwd:
                    editors[uname] = pwd
    if not editors:
        editors["editor"] = os.getenv("DEMO_EDITOR_PASS", "editor123")
    return editors


def _hash_password(password: str, salt: str = "reviewmate_editor_salt") -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    actual_hex = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(actual_hex, expected_hex)


def _issue_token(username: str) -> str:
    payload = f"{username}:editor"
    sig = hmac.new(AUTH_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{username}|editor|{sig}"


def _parse_token(token: str) -> Optional[dict]:
    parts = token.split("|")
    if len(parts) != 3:
        return None
    username, role, sig = parts
    if role != "editor" or not username:
        return None
    expected_sig = hmac.new(AUTH_SECRET.encode("utf-8"), f"{username}:editor".encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    return {"username": username, "role": "editor"}


def _sync_editors_to_db(db: Session) -> None:
    configured = _get_configured_editors()
    for uname, pwd in configured.items():
        existing = db.query(models.UserAccount).filter(models.UserAccount.username == uname).first()
        new_hash = _hash_password(pwd)
        if not existing:
            db.add(
                models.UserAccount(
                    username=uname,
                    role="editor",
                    password_hash=new_hash,
                )
            )
        else:
            existing.role = "editor"
            if not _verify_password(pwd, existing.password_hash):
                existing.password_hash = new_hash
    db.commit()


def require_editor(authorization: Optional[str] = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Editor login required.")
    token = authorization.removeprefix("Bearer ").strip()
    user = _parse_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    return user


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


ACADEMIC_MARKERS = (
    "abstract",
    "abstrak",
    "introduction",
    "pendahuluan",
    "method",
    "methodology",
    "metode",
    "metodologi",
    "result",
    "results",
    "hasil",
    "discussion",
    "pembahasan",
    "conclusion",
    "kesimpulan",
    "references",
    "bibliography",
    "daftar pustaka",
    "keywords",
    "kata kunci",
)


def _validate_academic_file(content: bytes, safe_filename: str) -> None:
    lower_name = safe_filename.lower()
    extracted_text = ""

    if lower_name.endswith(".docx"):
        if not content.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=400,
                detail="Invalid .docx file: file signature does not match Word OpenXML archive.",
            )
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid .docx structure: missing word/document.xml (renamed archive or wrong Office format).",
                    )
            doc = Document(io.BytesIO(content))
            parts = [p.text for p in doc.paragraphs if p.text]
            for table in doc.tables:
                for row in table.rows:
                    parts.extend(cell.text for cell in row.cells if cell.text)
            extracted_text = "\n".join(parts)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=400, detail="Corrupted or unreadable .docx file.")

    elif lower_name.endswith(".pdf"):
        if not content.lstrip().startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid .pdf file: missing %PDF- header.",
            )
        try:
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise HTTPException(
                    status_code=422,
                    detail="Encrypted/password-protected PDF files are not supported.",
                )
            if len(reader.pages) == 0:
                raise HTTPException(status_code=400, detail="PDF contains zero pages.")
            pages_text = [(page.extract_text() or "") for page in reader.pages[:25]]
            extracted_text = "\n".join(pages_text)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=400, detail="Corrupted or unreadable .pdf file.")

    words = re.findall(r"\b\w+\b", extracted_text)
    if len(words) < 150:
        raise HTTPException(
            status_code=422,
            detail=f"Rejected: document has only {len(words)} words (scanned image PDF, blank form, or non-manuscript file). Minimum 150 words of selectable text required.",
        )

    lower_text = extracted_text.lower()
    matched_markers = sum(
        1 for marker in ACADEMIC_MARKERS if re.search(rf"\b{re.escape(marker)}\b", lower_text)
    )
    if matched_markers < 2:
        raise HTTPException(
            status_code=422,
            detail="Rejected: uploaded file does not look like an academic manuscript (missing standard sections such as Abstract, Introduction, Method, Conclusion, or References).",
        )


@app.post("/api/auth/register", response_model=schemas.TokenResponse)
def register_editor(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    uname = payload.username.strip()
    if not re.match(r"^[A-Za-z0-9_.-]{2,100}$", uname):
        raise HTTPException(
            status_code=400,
            detail="Username may only contain letters, numbers, underscores, dots, or hyphens.",
        )
    try:
        existing = db.query(models.UserAccount).filter(models.UserAccount.username == uname).first()
        if existing:
            raise HTTPException(status_code=409, detail="Editor account with this username already exists.")

        new_user = models.UserAccount(
            username=uname,
            role="editor",
            password_hash=_hash_password(payload.password),
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        token = _issue_token(new_user.username)
        return {
            "access_token": token,
            "token_type": "bearer",
            "username": new_user.username,
            "role": "editor",
        }
    except HTTPException:
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=503, detail="Database unavailable during registration.")


@app.post("/api/auth/login", response_model=schemas.TokenResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    try:
        _sync_editors_to_db(db)
        uname = payload.username.strip()
        user = db.query(models.UserAccount).filter(models.UserAccount.username == uname).first()
        if not user or not _verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid editor username or password.")
        token = _issue_token(user.username)
        return {
            "access_token": token,
            "token_type": "bearer",
            "username": user.username,
            "role": "editor",
        }
    except HTTPException:
        raise
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=503, detail="Database unavailable during sign-in.")


@app.get("/api/auth/me")
def get_me(editor: dict = Depends(require_editor)):
    return editor


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "Neon Cloud PostgreSQL"}
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable.")


@app.get("/api/presets")
def list_presets(_editor: dict = Depends(require_editor)):
    return list(PRESETS.values())


@app.get("/api/csl-styles")
def get_csl_styles(_editor: dict = Depends(require_editor)):
    return list_available_csl_styles()


@app.get("/api/csl-preview")
def preview_csl_style(
    filename: str = Query(..., min_length=1, max_length=255),
    _editor: dict = Depends(require_editor),
):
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
    editor: dict = Depends(require_editor),
):
    owner = editor["username"]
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

    _validate_academic_file(content, safe_filename)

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
                .filter(
                    models.Manuscript.id == manuscript_id,
                    models.Manuscript.owner_username == owner,
                )
                .first()
            )
            if not manuscript:
                raise HTTPException(status_code=404, detail="Target manuscript not found.")

        if not manuscript:
            manuscript = (
                db.query(models.Manuscript)
                .filter(
                    models.Manuscript.title == result["title"],
                    models.Manuscript.owner_username == owner,
                )
                .first()
            )

        if not manuscript:
            manuscript = models.Manuscript(
                owner_username=owner,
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
    editor: dict = Depends(require_editor),
):
    owner = editor["username"]
    try:
        base_q = db.query(models.Manuscript).filter(models.Manuscript.owner_username == owner)
        total = base_q.count()
        offset = (page - 1) * page_size
        items = (
            base_q.order_by(models.Manuscript.id.desc())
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
    editor: dict = Depends(require_editor),
):
    owner = editor["username"]
    manuscript = (
        db.query(models.Manuscript)
        .filter(
            models.Manuscript.id == manuscript_id,
            models.Manuscript.owner_username == owner,
        )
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
    editor: dict = Depends(require_editor),
):
    owner = editor["username"]
    manuscript = (
        db.query(models.Manuscript)
        .filter(
            models.Manuscript.id == manuscript_id,
            models.Manuscript.owner_username == owner,
        )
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
