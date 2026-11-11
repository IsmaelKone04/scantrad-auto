"""Étape 2 — Détection des bulles de dialogue (YOLOv8).

Modèle : ``ogkalu/comic-speech-bubble-detector-yolov8m`` (HuggingFace Hub),
un YOLOv8 entraîné spécifiquement sur des bulles de BD/manga/manhwa.
Téléchargé automatiquement au premier usage puis mis en cache (HF_HOME).
"""

from __future__ import annotations

import logging
from typing import Any

import cv2
import numpy as np

from core.config import get_settings
from worker.types import Bubble

logger = logging.getLogger(__name__)


class BubbleDetector:
    """Détecte les bulles et construit le masque de texte à effacer."""

    def __init__(self) -> None:
        self._model: Any = None  # chargé paresseusement (lourd)

    # ------------------------------------------------------------------
    # Chargement du modèle
    # ------------------------------------------------------------------
    def _resolve_weights(self) -> str:
        """Télécharge (ou récupère du cache) les poids YOLO depuis HuggingFace."""
        from huggingface_hub import hf_hub_download, list_repo_files

        settings = get_settings()
        repo = settings.bubble_model_repo
        filename = settings.bubble_model_file
        if not filename:
            # Auto-détection : premier fichier .pt du dépôt
            candidates = [f for f in list_repo_files(repo) if f.endswith(".pt")]
            if not candidates:
                raise RuntimeError(f"Aucun fichier .pt dans le dépôt HuggingFace « {repo} »")
            filename = sorted(candidates)[0]
        path = hf_hub_download(repo_id=repo, filename=filename)
        logger.info("Poids du détecteur de bulles : %s / %s", repo, filename)
        return path

    def _ensure_model(self) -> Any:
        if self._model is None:
            from ultralytics import YOLO

            self._model = YOLO(self._resolve_weights())
        return self._model

    # ------------------------------------------------------------------
    # Détection
    # ------------------------------------------------------------------
    def detect(self, image: np.ndarray) -> list[Bubble]:
        """Détecte les bulles d'une page.

        Args:
            image: page complète en BGR (convention OpenCV).

        Returns:
            Bulles triées en ordre de lecture : de haut en bas, puis de
            gauche à droite pour les bulles à hauteur similaire.
        """
        model = self._ensure_model()
        settings = get_settings()
        results = model.predict(image, conf=settings.bubble_confidence, verbose=False)

        bubbles: list[Bubble] = []
        height, width = image.shape[:2]

        for result in results:
            if result.boxes is None:
                continue
            boxes = result.boxes.xyxy.cpu().numpy()
            confidences = result.boxes.conf.cpu().numpy()
            for (x1, y1, x2, y2), conf in zip(boxes, confidences, strict=True):
                # Clamp aux bords de l'image
                x1_i = max(int(x1), 0)
                y1_i = max(int(y1), 0)
                x2_i = min(int(x2), width)
                y2_i = min(int(y2), height)
                w, h = x2_i - x1_i, y2_i - y1_i
                if w < 10 or h < 10:
                    continue  # détection dégénérée
                crop = image[y1_i:y2_i, x1_i:x2_i].copy()
                mask = self._build_mask(crop)
                bubbles.append(
                    Bubble(bbox=(x1_i, y1_i, w, h), crop=crop, mask=mask, confidence=float(conf))
                )

        # Ordre de lecture : par bandes horizontales (tolérance = 1/3 de la
        # hauteur médiane des bulles), puis gauche -> droite dans une bande.
        if bubbles:
            median_h = float(np.median([b.bbox[3] for b in bubbles]))
            band = max(median_h / 3.0, 1.0)
            bubbles.sort(key=lambda b: (round(b.bbox[1] / band), b.bbox[0]))

        logger.debug("%d bulle(s) détectée(s)", len(bubbles))
        return bubbles

    # ------------------------------------------------------------------
    # Masque de nettoyage
    # ------------------------------------------------------------------
    @staticmethod
    def _build_mask(crop: np.ndarray) -> np.ndarray:
        """Construit le masque de la zone intérieure de la bulle.

        Stratégie : les bulles sont très majoritairement claires sur fond
        dessiné. Un seuillage d'Otsu isole la zone claire ; le plus grand
        contour correspond à l'intérieur de la bulle. On l'érode légèrement
        pour ne pas toucher le contour dessiné de la bulle.

        Repli : si le seuillage échoue (bulle atypique), on prend un
        rectangle central couvrant 80 % du crop.
        """
        h, w = crop.shape[:2]
        fallback = np.zeros((h, w), dtype=np.uint8)
        margin_x, margin_y = int(w * 0.1), int(h * 0.1)
        fallback[margin_y : h - margin_y, margin_x : w - margin_x] = 255

        try:
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not contours:
                return fallback
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) < 0.2 * h * w:
                return fallback  # contour trop petit : pas fiable
            mask = np.zeros((h, w), dtype=np.uint8)
            cv2.drawContours(mask, [largest], -1, color=255, thickness=cv2.FILLED)
            # Érosion : préserve le trait de contour de la bulle
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            mask = cv2.erode(mask, kernel, iterations=2)
            return mask
        except cv2.error:
            logger.warning("Échec du seuillage de bulle — masque rectangulaire utilisé")
            return fallback
