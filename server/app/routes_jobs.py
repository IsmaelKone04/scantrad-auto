"""Routes /api/jobs : création (mise en file), suivi, téléchargement, lecteur."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import require_token
from core import files, languages
from core.config import get_settings
from core.db import get_db
from core.models import Chapter, TranslationJob
from core.schemas import JobCreateIn, JobOut, PageCountOut

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/jobs", tags=["jobs"], dependencies=[Depends(require_token)])


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreateIn, db: Session = Depends(get_db)) -> TranslationJob:
    """Crée un job de traduction et le met en file d'attente.

    Idempotence : si un job identique (même chapitre, mêmes langues, même
    moteur, même format) est déjà en attente, en cours ou terminé, il est
    retourné tel quel — on ne relance pas un pipeline IA coûteux pour rien.
    """
    chapter = db.get(Chapter, payload.chapter_id)
    if chapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Chapitre introuvable.")

    if not languages.is_pair_supported(payload.source_lang, payload.target_lang):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail=f"Paire de langues non supportée : {payload.source_lang} → {payload.target_lang}",
        )

    if payload.translation_engine == "deepl" and not get_settings().deepl_api_key:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Moteur DeepL indisponible : aucune clé API configurée (SCANTRAD_DEEPL_API_KEY).",
        )

    # Idempotence
    stmt = select(TranslationJob).where(
        TranslationJob.chapter_id == payload.chapter_id,
        TranslationJob.source_lang == payload.source_lang,
        TranslationJob.target_lang == payload.target_lang,
        TranslationJob.translation_engine == payload.translation_engine,
        TranslationJob.output_format == payload.output_format,
        TranslationJob.status.in_(("pending", "running", "done")),
    )
    existing = db.scalars(stmt).first()
    if existing is not None:
        logger.info("Job identique déjà présent (%s, statut=%s) : réutilisé", existing.id, existing.status)
        return existing

    job = TranslationJob(
        chapter_id=payload.chapter_id,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
        translation_engine=payload.translation_engine,
        output_format=payload.output_format,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    logger.info(
        "Job créé : %s (%s→%s, %s, %s)",
        job.id, job.source_lang, job.target_lang, job.translation_engine, job.output_format,
    )
    return job


@router.get("", response_model=list[JobOut])
def list_jobs(
    status_filter: str | None = None,
    chapter_id: str | None = None,
    db: Session = Depends(get_db),
) -> list[TranslationJob]:
    """Liste des jobs, filtrable par statut et/ou chapitre."""
    stmt = select(TranslationJob).order_by(TranslationJob.created_at.desc())
    if status_filter:
        stmt = stmt.where(TranslationJob.status == status_filter)
    if chapter_id:
        stmt = stmt.where(TranslationJob.chapter_id == chapter_id)
    return list(db.scalars(stmt))


def _load_job(job_id: str, db: Session) -> TranslationJob:
    job = db.get(TranslationJob, job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job introuvable.")
    return job


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)) -> TranslationJob:
    """Statut et progression d'un job — endpoint de polling du frontend."""
    return _load_job(job_id, db)


@router.get("/{job_id}/download")
def download_result(job_id: str, db: Session = Depends(get_db)) -> FileResponse:
    """Téléchargement du fichier traduit (CBZ ou PDF)."""
    job = _load_job(job_id, db)
    if job.status != "done" or not job.result_path:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Le job n'est pas terminé.")
    result = Path(job.result_path)
    if not result.is_file():
        raise HTTPException(status.HTTP_410_GONE, detail="Fichier résultat introuvable sur le disque.")

    stem = Path(job.chapter.original_filename).stem
    download_name = f"{stem}.{job.target_lang}.{job.output_format}"
    media_type = "application/pdf" if job.output_format == "pdf" else "application/vnd.comicbook+zip"
    return FileResponse(result, filename=download_name, media_type=media_type)


# ---------------------------------------------------------------------------
# Lecteur de la version traduite
# ---------------------------------------------------------------------------

def _result_fmt(job: TranslationJob) -> str:
    return "zip" if job.output_format == "cbz" else job.output_format


@router.get("/{job_id}/pages", response_model=PageCountOut)
def job_page_count(job_id: str, db: Session = Depends(get_db)) -> PageCountOut:
    job = _load_job(job_id, db)
    if job.status != "done" or not job.result_path:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Le job n'est pas terminé.")
    try:
        count = files.count_pages(Path(job.result_path), _result_fmt(job))
    except files.ChapterFileError as exc:
        raise HTTPException(status.HTTP_410_GONE, detail=str(exc)) from exc
    return PageCountOut(count=count)


@router.get("/{job_id}/pages/{index}")
def job_page(job_id: str, index: int, db: Session = Depends(get_db)) -> Response:
    """Renvoie l'image d'une page de la version traduite (base 0)."""
    job = _load_job(job_id, db)
    if job.status != "done" or not job.result_path:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Le job n'est pas terminé.")
    try:
        data, mime = files.read_page(Path(job.result_path), _result_fmt(job), index)
    except files.ChapterFileError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=3600"},
    )
