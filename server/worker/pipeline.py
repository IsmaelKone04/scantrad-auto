"""Orchestrateur du pipeline de traduction d'un chapitre.

Conçu pour être testable : chaque étape (détecteur, OCR, traducteur,
inpainter, renderer, assembleur) est injectée au constructeur, ce qui
permet de tester l'orchestration avec des doublures légères, sans
télécharger le moindre modèle IA.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

import numpy as np

from worker.types import Bubble

logger = logging.getLogger(__name__)

# Callback de progression : (pourcentage 0..100, nom de l'étape en cours)
ProgressCallback = Callable[[int, str], None]


# --- Contrats des étapes (duck typing vérifié statiquement) ----------------
class DetectorProtocol(Protocol):
    def detect(self, image: np.ndarray) -> list[Bubble]: ...


class OCRProtocol(Protocol):
    def recognize(self, crop: np.ndarray) -> str: ...


class TranslatorProtocol(Protocol):
    def translate_batch(self, texts: list[str]) -> list[str]: ...


class InpainterProtocol(Protocol):
    def clean(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray: ...


class RendererProtocol(Protocol):
    def render(
        self, image: np.ndarray, bbox: tuple[int, int, int, int], text: str
    ) -> np.ndarray: ...


class AssemblerProtocol(Protocol):
    def assemble(self, images: list[np.ndarray], output_path: Path, fmt: str) -> Path: ...


# Répartition de la progression par phase (bornes de pourcentage)
_PHASES = {
    "extract": (0, 10),
    "detect_ocr": (10, 55),
    "translate": (55, 70),
    "render": (70, 92),
    "assemble": (92, 100),
}


class TranslationPipeline:
    """Enchaîne les 6 étapes du scantrad sur un chapitre complet."""

    def __init__(
        self,
        detector: DetectorProtocol,
        ocr: OCRProtocol,
        translator: TranslatorProtocol,
        inpainter: InpainterProtocol,
        renderer: RendererProtocol,
        assembler: AssemblerProtocol,
    ) -> None:
        self.detector = detector
        self.ocr = ocr
        self.translator = translator
        self.inpainter = inpainter
        self.renderer = renderer
        self.assembler = assembler

    # ------------------------------------------------------------------
    @staticmethod
    def _phase_progress(phase: str, done: int, total: int) -> int:
        """Convertit une progression locale (done/total) en % global."""
        start, end = _PHASES[phase]
        if total <= 0:
            return end
        return int(start + (end - start) * min(done / total, 1.0))

    @staticmethod
    def _load_image(path: Path) -> np.ndarray:
        """Charge une image en BGR via Pillow (évite les soucis d'Unicode
        dans les chemins qu'a cv2.imread sous Windows)."""
        from PIL import Image

        with Image.open(path) as img:
            rgb = np.array(img.convert("RGB"))
        return rgb[:, :, ::-1].copy()

    # ------------------------------------------------------------------
    def run(
        self,
        page_paths: list[Path],
        output_path: Path,
        output_format: str,
        on_progress: ProgressCallback,
    ) -> Path:
        """Traduit un chapitre complet.

        Args:
            page_paths: images des pages, dans l'ordre de lecture.
            output_path: fichier final à produire.
            output_format: 'cbz' ou 'pdf'.
            on_progress: callback appelé à chaque avancée (pct, étape).

        Returns:
            Chemin du fichier final produit.
        """
        total_pages = len(page_paths)
        on_progress(self._phase_progress("extract", 1, 1), "extract")

        # --- Phase A : détection des bulles + OCR, page par page -------
        pages: list[np.ndarray] = []
        page_bubbles: list[list[Bubble]] = []
        all_texts: list[str] = []
        # (page, index de bulle) -> position dans all_texts
        text_positions: list[list[int]] = []

        for page_index, path in enumerate(page_paths):
            image = self._load_image(path)
            try:
                bubbles = self.detector.detect(image)
            except Exception:
                logger.exception("Détection échouée page %d — page laissée telle quelle", page_index + 1)
                bubbles = []

            positions: list[int] = []
            for bubble in bubbles:
                text = self.ocr.recognize(bubble.crop)
                positions.append(len(all_texts))
                all_texts.append(text)

            pages.append(image)
            page_bubbles.append(bubbles)
            text_positions.append(positions)
            on_progress(
                self._phase_progress("detect_ocr", page_index + 1, total_pages), "detect_ocr"
            )

        logger.info(
            "OCR terminé : %d bulle(s) sur %d page(s)",
            sum(len(b) for b in page_bubbles), total_pages,
        )

        # --- Phase B : traduction de TOUT le chapitre en un lot --------
        # (bien plus efficace que bulle par bulle, et permet à DeepL de
        # bénéficier d'un contexte global)
        translated = self.translator.translate_batch(all_texts)
        on_progress(self._phase_progress("translate", 1, 1), "translate")

        # --- Phase C : inpainting + rendu du texte, page par page ------
        final_pages: list[np.ndarray] = []
        for page_index, (image, bubbles, positions) in enumerate(
            zip(pages, page_bubbles, text_positions, strict=True)
        ):
            for bubble, text_pos in zip(bubbles, positions, strict=True):
                original = all_texts[text_pos]
                translation = translated[text_pos]
                if not original.strip() or not translation.strip():
                    continue  # rien d'écrit ou rien à écrire : on préserve le dessin
                x, y, w, h = bubble.bbox
                try:
                    cleaned = self.inpainter.clean(image[y : y + h, x : x + w], bubble.mask)
                    image[y : y + h, x : x + w] = cleaned
                    image = self.renderer.render(image, bubble.bbox, translation)
                except Exception:
                    logger.exception(
                        "Rendu échoué pour une bulle de la page %d — bulle ignorée", page_index + 1
                    )
            final_pages.append(image)
            on_progress(self._phase_progress("render", page_index + 1, total_pages), "render")

        # --- Phase D : assemblage --------------------------------------
        result = self.assembler.assemble(final_pages, output_path, output_format)
        on_progress(100, "assemble")
        return result
