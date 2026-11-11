"""File d'attente des jobs, directement en base de données.

Ce module remplace Celery + Redis : la table ``translation_jobs`` EST la
file. Il est volontairement sans dépendance IA (importable et testable
sans OpenCV/PyTorch/Paddle).

Garantie de concurrence : la réclamation d'un job est une mise à jour
conditionnelle (``UPDATE ... WHERE status='pending'``) — si plusieurs
workers tournent, un seul « gagne » chaque job.
"""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import select, update

from core.db import get_session_factory
from core.models import TranslationJob, utcnow

logger = logging.getLogger(__name__)


def claim_next_job() -> str | None:
    """Réclame atomiquement le plus ancien job en attente.

    Returns:
        L'id du job réclamé (désormais ``running``), ou None si file vide.
    """
    with get_session_factory()() as session:
        job_id = session.scalars(
            select(TranslationJob.id)
            .where(TranslationJob.status == "pending")
            .order_by(TranslationJob.created_at)
            .limit(1)
        ).first()
        if job_id is None:
            return None
        result = session.execute(
            update(TranslationJob)
            .where(TranslationJob.id == job_id, TranslationJob.status == "pending")
            .values(
                status="running",
                started_at=utcnow(),
                progress_pct=0,
                current_step="extract",
                error_message=None,
                attempts=TranslationJob.attempts + 1,
            )
        )
        session.commit()
        return job_id if result.rowcount == 1 else None


def update_progress(job_id: str, pct: int, step: str) -> None:
    """Écrit la progression (session courte : visible immédiatement par l'API)."""
    with get_session_factory()() as session:
        session.execute(
            update(TranslationJob)
            .where(TranslationJob.id == job_id)
            .values(progress_pct=pct, current_step=step)
        )
        session.commit()


def finish_job(
    job_id: str, *, result_path: Path | None, error: str | None, max_attempts: int
) -> None:
    """Clôture un job : succès, remise en file pour un nouvel essai, ou erreur.

    Args:
        job_id: identifiant du job.
        result_path: fichier produit (si succès).
        error: message d'erreur (si échec).
        max_attempts: nombre maximal d'essais avant erreur définitive.
    """
    with get_session_factory()() as session:
        job = session.get(TranslationJob, job_id)
        if job is None:
            return
        if error is None and result_path is not None:
            job.status = "done"
            job.progress_pct = 100
            job.current_step = "done"
            job.result_path = str(result_path)
            job.result_size_bytes = result_path.stat().st_size
            job.finished_at = utcnow()
            logger.info("Job %s terminé : %s", job_id, result_path.name)
        elif job.attempts < max_attempts:
            job.status = "pending"
            job.current_step = "pending"
            job.progress_pct = 0
            job.error_message = error
            logger.warning(
                "Job %s échoué (essai %d/%d) — remis en file : %s",
                job_id, job.attempts, max_attempts, error,
            )
        else:
            job.status = "error"
            job.current_step = "error"
            job.error_message = error
            job.finished_at = utcnow()
            logger.error("Job %s en erreur définitive : %s", job_id, error)
        session.commit()


def requeue_orphans() -> int:
    """Remet en file les jobs restés ``running`` après un crash ou un
    arrêt brutal du worker : aucune tâche n'est jamais perdue.

    Returns:
        Nombre de jobs remis en file.
    """
    with get_session_factory()() as session:
        result = session.execute(
            update(TranslationJob)
            .where(TranslationJob.status == "running")
            .values(status="pending", current_step="pending", progress_pct=0)
        )
        session.commit()
        if result.rowcount:
            logger.info("%d job(s) orphelin(s) remis en file", result.rowcount)
        return result.rowcount
