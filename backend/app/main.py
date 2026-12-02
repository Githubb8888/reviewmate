from urllib.parse import parse_qs, urlencode
from typing import List
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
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

app = FastAPI(title="ReviewMate Editorial Preflight API", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "database": "Neon Cloud PostgreSQL"}


@app.get("/api/presets")
def list_presets():
    return list(PRESETS.values())


@app.get("/api/csl-styles")
def get_csl_styles():
    return list_available_csl_styles()


@app.get("/api/csl-preview")
def preview_csl_style(filename: str):
    return {
        "filename": filename,
        "example": format_reference_example(filename),
    }


@app.post("/api/audit", response_model=schemas.ManuscriptOut)
async def upload_and_audit(
    file: UploadFile = File(...),
    preset_id: str = Form("jurnal_pencerahan"),
    csl_file: str | None = Form(None),
    manuscript_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    if not file.filename.lower().endswith((".docx", ".pdf")):
        raise HTTPException(
            status_code=400,
            detail="Only Microsoft Word (.docx) and PDF (.pdf) files are supported.",
        )
    content = await file.read()
    try:
        result = audit_docx(content, file.filename, preset_id, csl_file)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Unable to parse file: {str(e)}")

    manuscript = None
    if manuscript_id:
        manuscript = (
            db.query(models.Manuscript)
            .filter(models.Manuscript.id == manuscript_id)
            .first()
        )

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
        filename=file.filename,
        readiness_score=result["readiness_score"],
        category_scores=result["category_scores"],
        issues=result["issues"],
        decision=result["decision"],
    )
    db.add(review_round)
    db.commit()
    db.refresh(manuscript)
    return manuscript


@app.get("/api/manuscripts", response_model=List[schemas.ManuscriptOut])
def get_manuscripts(db: Session = Depends(get_db)):
    return db.query(models.Manuscript).order_by(models.Manuscript.id.desc()).all()


@app.patch("/api/manuscripts/{manuscript_id}", response_model=schemas.ManuscriptOut)
def update_manuscript_decision(
    manuscript_id: int,
    payload: schemas.DecisionUpdate,
    db: Session = Depends(get_db),
):
    manuscript = (
        db.query(models.Manuscript)
        .filter(models.Manuscript.id == manuscript_id)
        .first()
    )
    if not manuscript:
        raise HTTPException(status_code=404, detail="Manuscript record not found.")

    manuscript.status = payload.status
    if manuscript.rounds:
        latest_round = manuscript.rounds[-1]
        latest_round.decision = payload.status
        latest_round.reviewer_notes = payload.reviewer_notes or ""

    db.commit()
    db.refresh(manuscript)
    return manuscript


@app.delete("/api/manuscripts/{manuscript_id}")
def delete_manuscript(manuscript_id: int, db: Session = Depends(get_db)):
    manuscript = (
        db.query(models.Manuscript)
        .filter(models.Manuscript.id == manuscript_id)
        .first()
    )
    if not manuscript:
        raise HTTPException(status_code=404, detail="Manuscript record not found.")
    db.delete(manuscript)
    db.commit()
    return {"deleted": True}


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