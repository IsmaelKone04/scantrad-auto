"""Routes /api/chapters : upload, liste, détail, suppression, pages originales."""

from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.deps import require_token
from core import files
from core.config import get_settings
from core.db import get_db
from core.models import Chapter
from core.schemas import ChapterDetailOut, ChapterOut, PageCountOut

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chapters", tags=["chapters"], dependencies=[Depends(require_token)])

_UPLOAD_CHUNK = 1024 * 1024  # 1 Mo


@router.post("", response_model=ChapterOut, status_code=status.HTTP_201_CREATED)
async def upload_chapter(file: UploadFile, db: Session = Depends(get_db)) -> Chapter:
    """Reçoit un fichier .cbz/.zip/.pdf, le valide et l'enregistre.

    Le fichier est écrit en streaming par blocs de 1 Mo avec contrôle de
    taille au fil de l'eau : un fichier trop gros est rejeté sans jamais
    être chargé entièrement en mémoire.
    """
    settings = get_settings()
    filename = file.filename or "chapitre"

    try:
        fmt = files.detect_format(filename)
    except files.ChapterFileError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    chapter_id = str(uuid.uuid4())
    # Le nom disque est un UUID contrôlé par nous : le nom fourni par le
    # client n'est jamais utilisé comme chemin (anti path-traversal).
    dest_dir = settings.originals_dir / chapter_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"original.{fmt}"

    max_bytes = settings.max_upload_mb * 1024 * 1024
    written = 0
    try:
        with dest.open("wb") as out:
            while chunk := await file.read(_UPLOAD_CHUNK):
                written += len(chunk)
                if written > max_bytes:
                    raise HTTPException(
                        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Fichier trop volumineux (max {settings.max_upload_mb} Mo).",
                    )
                out.write(chunk)
    except HTTPException:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise
    except OSError as exc:
        shutil.rmtree(dest_dir, ignore_errors=True)
        logger.exception("Échec d'écriture de l'upload")
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Échec d'écriture du fichier."
        ) from exc

    if written == 0:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Fichier vide.")

    # Validation du contenu : un fichier corrompu est rejeté immédiatement,
    # plutôt que de faire échouer un job de traduction plus tard.
    try:
        page_count = files.count_pages(dest, fmt)
    except files.ChapterFileError as exc:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if page_count == 0:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Le fichier ne contient aucune page.")

    chapter = Chapter(
        id=chapter_id,
        original_filename=Path(filename).name[:255],
        file_format=fmt,
        storage_path=str(dest),
        page_count=page_count,
        status="uploaded",
    )
    db.add(chapter)
    db.commit()
    db.refresh(chapter)
    logger.info("Chapitre uploadé : %s (%s, %d pages)", chapter.id, fmt, page_count)
    return chapter


@router.get("", response_model=list[ChapterOut])
def list_chapters(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)) -> list[Chapter]:
    """Liste paginée des chapitres, du plus récent au plus ancien."""
    stmt = (
        select(Chapter)
        .order_by(Chapter.uploaded_at.desc())
        .offset(max(skip, 0))
        .limit(min(max(limit, 1), 200))
    )
    return list(db.scalars(stmt))


@router.get("/{chapter_id}", response_model=ChapterDetailOut)
def get_chapter(chapter_id: str, db: Session = Depends(get_db)) -> Chapter:
    """Détail d'un chapitre avec l'historique de ses jobs de traduction."""
    stmt = select(Chapter).options(selectinload(Chapter.jobs)).where(Chapter.id == chapter_id)
    chapter = db.scalars(stmt).first()
    if chapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Chapitre introuvable.")
    return chapter


@router.delete("/{chapter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chapter(chapter_id: str, db: Session = Depends(get_db)) -> Response:
    """Supprime un chapitre, ses jobs (cascade BDD) et tous ses fichiers."""
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Chapitre introuvable.")

    settings = get_settings()
    # Fichiers résultats des jobs, puis dossier original
    for job in chapter.jobs:
        if job.result_path:
            Path(job.result_path).unlink(missing_ok=True)
    shutil.rmtree(settings.originals_dir / chapter.id, ignore_errors=True)

    db.delete(chapter)
    db.commit()
    logger.info("Chapitre supprimé : %s", chapter_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Pages originales (lecteur « version originale »)
# ---------------------------------------------------------------------------

def _load_chapter(chapter_id: str, db: Session) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Chapitre introuvable.")
    return chapter


@router.get("/{chapter_id}/pages", response_model=PageCountOut)
def chapter_page_count(chapter_id: str, db: Session = Depends(get_db)) -> PageCountOut:
    chapter = _load_chapter(chapter_id, db)
    return PageCountOut(count=chapter.page_count or 0)


@router.get("/{chapter_id}/pages/{index}")
def chapter_page(chapter_id: str, index: int, db: Session = Depends(get_db)) -> Response:
    """Renvoie l'image d'une page du fichier original (base 0)."""
    chapter = _load_chapter(chapter_id, db)
    try:
        data, mime = files.read_page(Path(chapter.storage_path), chapter.file_format, index)
    except files.ChapterFileError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=3600"},
    )
