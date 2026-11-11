"""Tests de la file d'attente en base (worker/jobqueue.py)."""

from __future__ import annotations

from pathlib import Path

from core.models import Chapter, TranslationJob
from tests.conftest import make_cbz_bytes
from worker import jobqueue


def _seed_job(session_factory, status: str = "pending", attempts: int = 0) -> str:
    with session_factory() as session:
        chapter = Chapter(
            original_filename="c.cbz", file_format="cbz",
            storage_path="/x/c.cbz", page_count=3,
        )
        session.add(chapter)
        session.flush()
        job = TranslationJob(
            chapter_id=chapter.id, source_lang="zh", target_lang="fr",
            status=status, attempts=attempts,
        )
        session.add(job)
        session.commit()
        return job.id


def _get_job(session_factory, job_id: str) -> TranslationJob:
    with session_factory() as session:
        job = session.get(TranslationJob, job_id)
        assert job is not None
        return job


def test_claim_empty_queue(session_factory) -> None:
    assert jobqueue.claim_next_job() is None


def test_claim_marks_running_and_increments_attempts(session_factory) -> None:
    job_id = _seed_job(session_factory)
    claimed = jobqueue.claim_next_job()
    assert claimed == job_id

    job = _get_job(session_factory, job_id)
    assert job.status == "running"
    assert job.attempts == 1
    assert job.started_at is not None

    # Le job n'est plus réclamable
    assert jobqueue.claim_next_job() is None


def test_claim_oldest_first(session_factory) -> None:
    first = _seed_job(session_factory)
    _second = _seed_job(session_factory)
    assert jobqueue.claim_next_job() == first


def test_update_progress(session_factory) -> None:
    job_id = _seed_job(session_factory)
    jobqueue.claim_next_job()
    jobqueue.update_progress(job_id, 42, "translate")

    job = _get_job(session_factory, job_id)
    assert job.progress_pct == 42
    assert job.current_step == "translate"


def test_finish_success(session_factory, tmp_path: Path) -> None:
    job_id = _seed_job(session_factory)
    jobqueue.claim_next_job()

    result = tmp_path / "out.cbz"
    result.write_bytes(make_cbz_bytes(1))
    jobqueue.finish_job(job_id, result_path=result, error=None, max_attempts=2)

    job = _get_job(session_factory, job_id)
    assert job.status == "done"
    assert job.progress_pct == 100
    assert job.result_path == str(result)
    assert job.result_size_bytes == result.stat().st_size
    assert job.finished_at is not None


def test_finish_failure_requeues_then_errors(session_factory) -> None:
    """1er échec : retour en file. 2e échec : erreur définitive."""
    job_id = _seed_job(session_factory)

    jobqueue.claim_next_job()
    jobqueue.finish_job(job_id, result_path=None, error="boom 1", max_attempts=2)
    job = _get_job(session_factory, job_id)
    assert job.status == "pending"
    assert job.error_message == "boom 1"

    assert jobqueue.claim_next_job() == job_id  # re-réclamé
    jobqueue.finish_job(job_id, result_path=None, error="boom 2", max_attempts=2)
    job = _get_job(session_factory, job_id)
    assert job.status == "error"
    assert job.error_message == "boom 2"
    assert job.finished_at is not None


def test_requeue_orphans(session_factory) -> None:
    job_id = _seed_job(session_factory, status="running")
    assert jobqueue.requeue_orphans() == 1
    job = _get_job(session_factory, job_id)
    assert job.status == "pending"
    # Un second appel ne touche plus rien
    assert jobqueue.requeue_orphans() == 0
