"""Étape 5a — Nettoyage du texte original (inpainting).

Moteur principal : LaMa (via ``simple-lama-inpainting``), excellent pour
reconstruire les fonds complexes. Repli automatique sur l'algorithme Telea
d'OpenCV si LaMa est indisponible (dépendance non installée, mémoire
insuffisante…) : moins joli sur les textures, mais toujours fonctionnel.
"""

from __future__ import annotations

import logging

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class Inpainter:
    """Efface le texte original d'une bulle en reconstruisant le fond."""

    def __init__(self) -> None:
        self._lama = None
        self._lama_failed = False

    def _ensure_lama(self) -> bool:
        """Tente de charger LaMa une seule fois ; mémorise l'échec éventuel."""
        if self._lama is not None:
            return True
        if self._lama_failed:
            return False
        try:
            from simple_lama_inpainting import SimpleLama

            self._lama = SimpleLama()  # télécharge le modèle au premier appel
            logger.info("Inpainting : LaMa chargé")
            return True
        except Exception:
            logger.warning("LaMa indisponible — repli sur OpenCV (Telea)", exc_info=True)
            self._lama_failed = True
            return False

    def clean(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """Efface la zone masquée d'une image.

        Args:
            image: image BGR (généralement le crop d'une bulle).
            mask: masque uint8 de même taille (255 = zone à effacer).

        Returns:
            Image nettoyée (BGR), de même taille que l'entrée.
        """
        # Dilatation légère : couvre l'anticrénelage au bord des lettres,
        # sinon un « fantôme » du texte original reste visible.
        kernel = np.ones((3, 3), np.uint8)
        dilated = cv2.dilate(mask, kernel, iterations=2)

        if self._ensure_lama():
            try:
                from PIL import Image

                pil_image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
                pil_mask = Image.fromarray(dilated)
                result = self._lama(pil_image, pil_mask)
                cleaned = cv2.cvtColor(np.array(result), cv2.COLOR_RGB2BGR)
                # SimpleLama redimensionne en interne à un multiple de 8 px ;
                # on revient strictement à la taille d'entrée avant de coller
                # le résultat dans l'image (sinon le crop ne correspond plus).
                if cleaned.shape[:2] != image.shape[:2]:
                    cleaned = cv2.resize(
                        cleaned, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_LANCZOS4
                    )
                return cleaned
            except Exception:
                logger.exception("Échec LaMa sur cette zone — repli OpenCV")

        # Repli : Telea (Fast Marching Method), robuste et sans modèle
        return cv2.inpaint(image, dilated, inpaintRadius=5, flags=cv2.INPAINT_TELEA)
