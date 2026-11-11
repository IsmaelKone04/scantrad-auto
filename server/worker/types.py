"""Types partagés par les étapes du pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # numpy n'est importé que pour le typage
    import numpy as np


@dataclass
class Bubble:
    """Une bulle de dialogue détectée sur une page.

    Attributes:
        bbox: (x, y, largeur, hauteur) en pixels dans l'image complète.
        crop: extrait de l'image correspondant à la bbox (BGR).
        mask: masque binaire de la zone à nettoyer, de la taille du crop
              (uint8 : 255 = zone à effacer/inpainter, 0 = à préserver).
        confidence: score de confiance de la détection (0..1).
    """

    bbox: tuple[int, int, int, int]
    crop: np.ndarray
    mask: np.ndarray
    confidence: float
