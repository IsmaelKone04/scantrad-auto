"""Pré-téléchargement des modèles IA dans le cache (HF_HOME).

Optionnel mais recommandé : évite d'attendre le téléchargement des modèles
(~2 Go au total) lors du tout premier job de traduction.

Usage : ``docker compose exec worker python -m worker.download_models``
"""

from __future__ import annotations

import logging
import sys

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def download_all() -> int:
    """Télécharge chaque modèle ; continue même si l'un échoue.

    Returns:
        Nombre d'échecs (0 = tout est en cache).
    """
    failures = 0

    # 1. Détecteur de bulles (YOLOv8)
    try:
        from worker.bubble_detector import BubbleDetector

        BubbleDetector()._resolve_weights()
        logger.info("✔ Détecteur de bulles en cache")
    except Exception:
        logger.exception("✘ Échec : détecteur de bulles")
        failures += 1

    # 2. Modèles PaddleOCR (chinois + anglais) — téléchargés à l'instanciation
    for lang in ("zh", "en"):
        try:
            from worker.ocr_engine import OCREngine

            OCREngine(lang)._ensure_ocr()
            logger.info("✔ PaddleOCR (%s) en cache", lang)
        except Exception:
            logger.exception("✘ Échec : PaddleOCR (%s)", lang)
            failures += 1

    # 3. Modèles de traduction MarianMT
    from worker.translator import MARIAN_MODELS, Translator

    for model_name in sorted(set(MARIAN_MODELS.values())):
        try:
            Translator._load_marian(model_name)
            logger.info("✔ %s en cache", model_name)
        except Exception:
            logger.exception("✘ Échec : %s", model_name)
            failures += 1

    # 4. LaMa (inpainting)
    try:
        from worker.inpainter import Inpainter

        if Inpainter()._ensure_lama():
            logger.info("✔ LaMa en cache")
        else:
            logger.warning("△ LaMa indisponible (le repli OpenCV sera utilisé)")
    except Exception:
        logger.exception("✘ Échec : LaMa")
        failures += 1

    return failures


if __name__ == "__main__":
    count = download_all()
    if count:
        logger.warning("%d téléchargement(s) en échec — réessayez plus tard.", count)
    else:
        logger.info("Tous les modèles sont en cache. 🎉")
    sys.exit(1 if count else 0)
