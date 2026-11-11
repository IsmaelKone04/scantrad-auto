"""Boucle principale du worker IA — remplace Celery + Redis + Flower.

Fonctionnement :
1. Toutes les N secondes, le worker cherche un job ``pending`` en base
   (voir ``worker/jobqueue.py`` pour la mécanique de file d'attente).
2. Il exécute le pipeline en écrivant la progression dans la même table
   que celle que lit le frontend : pas d'intermédiaire, pas de doublon.
3. Échec ? Le job retourne en ``pending`` (nouvel essai) jusqu'à
   ``SCANTRAD_JOB_MAX_ATTEMPTS``, puis passe en ``error`` avec le message.

Lancement : ``python -m worker.runner``
"""

from __future__ import annotations

import logging
import shutil
import signal
import sys
import time
from pathlib import Path
from types import FrameType

from core import files
from core.config import get_settings
from core.db import create_all, get_session_factory
from core.models import Chapter, TranslationJob
from worker import jobqueue
from worker.assembler import Assembler
from worker.bubble_detector import BubbleDetector
from worker.inpainter import Inpainter
from worker.ocr_engine import OCREngine
from worker.pipeline import TranslationPipeline
from worker.text_renderer import TextRenderer
from worker.translator import Translator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


class WorkerRunner:
    """Worker : réclame et exécute les jobs de traduction."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._stop_requested = False
        # Instances IA réutilisées entre les jobs (chargement coûteux).
        self._detector = BubbleDetector()
        self._inpainter = Inpainter()
        self._renderer = TextRenderer()
        self._ocr_cache: dict[str, OCREngine] = {}
        self._translator_cache: dict[tuple[str, str, str], Translator] = {}

    # ------------------------------------------------------------------
    # Arrêt propre (docker stop envoie SIGTERM)
    # ------------------------------------------------------------------
    def _install_signal_handlers(self) -> None:
        def handler(_sig: int, _frame: FrameType | None) -> None:
            logger.info("Arrêt demandé — fin du job en cours puis sortie.")
            self._stop_requested = True

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)

    # ------------------------------------------------------------------
    # Construction des étapes (avec cache)
    # ------------------------------------------------------------------
    def _get_ocr(self, source_lang: str) -> OCREngine:
        if source_lang not in self._ocr_cache:
            self._ocr_cache[source_lang] = OCREngine(source_lang)
        return self._ocr_cache[source_lang]

    def _get_translator(self, source: str, target: str, engine: str) -> Translator:
        key = (source, target, engine)
        if key not in self._translator_cache:
            self._translator_cache[key] = Translator(source, target, engine)
        return self._translator_cache[key]

    # ------------------------------------------------------------------
    # Exécution d'un job
    # ------------------------------------------------------------------
    def _run_job(self, job_id: str) -> None:
        # Recharge le job et son chapitre
        with get_session_factory()() as session:
            job = session.get(TranslationJob, job_id)
            if job is None:
                return
            chapter = session.get(Chapter, job.chapter_id)
            if chapter is None:
                jobqueue.finish_job(
                    job_id, result_path=None, error="Chapitre supprimé.",
                    max_attempts=0,  # inutile de réessayer
                )
                return
            source_lang, target_lang = job.source_lang, job.target_lang
            engine, output_format = job.translation_engine, job.output_format
            chapter_path = Path(chapter.storage_path)
            chapter_format = chapter.file_format

        work_dir = self.settings.tmp_dir / job_id
        try:
            # Étape 1 : extraction des pages
            pages = files.extract_images(
                chapter_path, chapter_format, work_dir / "pages", dpi=self.settings.render_dpi
            )
            jobqueue.update_progress(job_id, 10, "extract")

            # Étapes 2→6 : pipeline IA
            pipeline = TranslationPipeline(
                detector=self._detector,
                ocr=self._get_ocr(source_lang),
                translator=self._get_translator(source_lang, target_lang, engine),
                inpainter=self._inpainter,
                renderer=self._renderer,
                assembler=Assembler(),
            )
            output_path = self.settings.results_dir / f"{job_id}.{output_format}"
            result = pipeline.run(
                pages,
                output_path,
                output_format,
                on_progress=lambda pct, step: jobqueue.update_progress(job_id, pct, step),
            )
            jobqueue.finish_job(
                job_id, result_path=result, error=None,
                max_attempts=self.settings.job_max_attempts,
            )
        except Exception as exc:
            logger.exception("Échec du job %s", job_id)
            jobqueue.finish_job(
                job_id, result_path=None, error=f"{type(exc).__name__}: {exc}",
                max_attempts=self.settings.job_max_attempts,
            )
        finally:
            # Nettoyage garanti des fichiers temporaires
            shutil.rmtree(work_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    def run_forever(self) -> None:
        """Boucle principale : réclame et traite les jobs jusqu'à l'arrêt."""
        self._install_signal_handlers()
        self.settings.ensure_dirs()
        create_all()
        jobqueue.requeue_orphans()
        logger.info(
            "Worker démarré — scrutation toutes les %.1fs", self.settings.worker_poll_seconds
        )
        while not self._stop_requested:
            job_id = jobqueue.claim_next_job()
            if job_id is None:
                time.sleep(self.settings.worker_poll_seconds)
                continue
            logger.info("Job réclamé : %s", job_id)
            self._run_job(job_id)
        logger.info("Worker arrêté proprement.")


def main() -> None:
    try:
        WorkerRunner().run_forever()
    except Exception:
        logger.exception("Erreur fatale du worker")
        sys.exit(1)


if __name__ == "__main__":
    main()
