"""Étape 3 — Reconnaissance de texte (PaddleOCR).

=== Note sur le chinois vertical ===============================================
Le chinois traditionnel (fréquent dans les manhua) s'écrit souvent
VERTICALEMENT : les caractères se lisent de HAUT en BAS dans une colonne,
et les colonnes se lisent de DROITE à GAUCHE.

PaddleOCR, avec ``use_angle_cls=True``, détecte l'orientation de chaque
ligne individuellement et sait lire les caractères, mais il renvoie les
lignes dans un ordre géométrique « occidental » (haut->bas, gauche->droite).
Pour reconstituer la phrase correcte en mise en page verticale, il faut
réordonner : d'abord par X DÉCROISSANT (colonne la plus à droite en
premier), puis par Y CROISSANT au sein de chaque colonne.
C'est ce que fait ``_reorder_vertical_text`` ci-dessous : les lignes sont
regroupées en colonnes par proximité de leur centre X (tolérance = largeur
médiane des boîtes), les colonnes triées de droite à gauche, et le contenu
de chaque colonne lu de haut en bas.
================================================================================
"""

from __future__ import annotations

import logging
import statistics
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# Score de confiance minimal pour garder une ligne OCR
MIN_CONFIDENCE = 0.6

# Correspondance codes langue projet -> codes PaddleOCR
PADDLE_LANGS = {"zh": "ch", "en": "en"}


class OCRLine:
    """Une ligne reconnue : boîte englobante + texte + score."""

    __slots__ = ("x_center", "y_center", "width", "height", "text")

    def __init__(self, box: list[list[float]], text: str) -> None:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        self.x_center = (min(xs) + max(xs)) / 2
        self.y_center = (min(ys) + max(ys)) / 2
        self.width = max(xs) - min(xs)
        self.height = max(ys) - min(ys)
        self.text = text


class OCREngine:
    """Encapsule PaddleOCR pour une langue source donnée."""

    def __init__(self, source_lang: str) -> None:
        if source_lang not in PADDLE_LANGS:
            raise ValueError(f"Langue OCR non supportée : {source_lang}")
        self.source_lang = source_lang
        self._ocr: Any = None  # chargé paresseusement

    def _ensure_ocr(self) -> Any:
        if self._ocr is None:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(
                use_angle_cls=True,  # indispensable pour le texte vertical/incliné
                lang=PADDLE_LANGS[self.source_lang],
                use_gpu=False,  # CPU par défaut (budget zéro) ; CUDA possible
                show_log=False,
            )
            logger.info("PaddleOCR initialisé (lang=%s)", PADDLE_LANGS[self.source_lang])
        return self._ocr

    def recognize(self, crop: np.ndarray) -> str:
        """Reconnaît le texte d'un crop de bulle.

        Args:
            crop: image BGR de la bulle.

        Returns:
            Texte brut reconstitué dans l'ordre de lecture ('' si rien).
        """
        ocr = self._ensure_ocr()
        try:
            result = ocr.ocr(crop, cls=True)
        except Exception:
            logger.exception("Échec OCR sur un crop — bulle ignorée")
            return ""

        # Format PaddleOCR : [ [ [box, (texte, score)], ... ] ]  (1 élément par image)
        if not result or not result[0]:
            return ""

        lines: list[OCRLine] = []
        for entry in result[0]:
            try:
                box, (text, score) = entry
            except (TypeError, ValueError):
                continue
            if score < MIN_CONFIDENCE or not text.strip():
                continue
            lines.append(OCRLine(box, text.strip()))

        if not lines:
            return ""

        if self._is_vertical_layout(lines):
            return self._reorder_vertical_text(lines)

        # Mise en page horizontale : haut -> bas, puis gauche -> droite
        lines.sort(key=lambda ln: (ln.y_center, ln.x_center))
        separator = "" if self.source_lang == "zh" else " "
        return separator.join(ln.text for ln in lines)

    # ------------------------------------------------------------------
    @staticmethod
    def _is_vertical_layout(lines: list[OCRLine]) -> bool:
        """Détecte une mise en page verticale.

        Heuristique : en vertical, chaque « ligne » détectée par PaddleOCR
        est une colonne étroite (plus haute que large) ou un caractère isolé.
        Si la majorité des boîtes ont un ratio hauteur/largeur > 1.2, on
        considère la mise en page verticale.
        """
        if len(lines) < 2:
            return False
        tall = sum(1 for ln in lines if ln.height > ln.width * 1.2)
        return tall >= len(lines) / 2

    @staticmethod
    def _reorder_vertical_text(lines: list[OCRLine]) -> str:
        """Réordonne des colonnes verticales : droite -> gauche, haut -> bas.

        1. Regroupe les lignes en colonnes : deux lignes appartiennent à la
           même colonne si leurs centres X sont distants de moins que la
           largeur médiane des boîtes.
        2. Trie les colonnes par X décroissant (droite d'abord).
        3. Au sein d'une colonne, trie par Y croissant (haut d'abord).
        """
        median_width = statistics.median(ln.width for ln in lines) or 1.0

        # Regroupement en colonnes (lignes triées par X décroissant)
        columns: list[list[OCRLine]] = []
        for line in sorted(lines, key=lambda ln: -ln.x_center):
            for column in columns:
                if abs(column[0].x_center - line.x_center) <= median_width:
                    column.append(line)
                    break
            else:
                columns.append([line])

        # Colonnes déjà en ordre droite->gauche ; tri interne haut->bas
        parts: list[str] = []
        for column in columns:
            column.sort(key=lambda ln: ln.y_center)
            parts.append("".join(ln.text for ln in column))
        return "".join(parts)
