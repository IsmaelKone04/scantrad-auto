"""Étape 5b — Rendu du texte traduit dans les bulles (Pillow).

Algorithme :
1. Découpe du texte en lignes sans couper les mots (word-wrap).
2. Recherche dichotomique de la plus grande taille de police qui fait
   tenir le bloc de texte dans la bulle (avec une marge intérieure).
3. Centrage horizontal et vertical du bloc dans la bulle.

Police : Comic Neue Bold (licence OFL — réellement libre, contrairement à
Anime Ace dont la licence interdit certains usages). Repli sur la police
par défaut de Pillow si le fichier est absent (tests, environnement nu).
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core.config import get_settings

logger = logging.getLogger(__name__)

# Bornes de la recherche de taille de police (pixels)
MIN_FONT_SIZE = 9
MAX_FONT_SIZE = 64
# Marge intérieure de la bulle, en fraction de sa largeur/hauteur
PADDING_RATIO = 0.10
# Interligne, en fraction de la taille de police
LINE_SPACING = 0.25


class TextRenderer:
    """Écrit le texte traduit, centré et ajusté, dans une bulle."""

    def __init__(self, font_path: str | Path | None = None) -> None:
        self.font_path = Path(font_path) if font_path else get_settings().font_path
        self._warned_fallback = False

    # ------------------------------------------------------------------
    def _load_font(self, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        """Charge la police à la taille voulue, avec repli silencieux."""
        try:
            return ImageFont.truetype(str(self.font_path), size=size)
        except OSError:
            if not self._warned_fallback:
                logger.warning(
                    "Police %s introuvable — police par défaut utilisée", self.font_path
                )
                self._warned_fallback = True
            try:
                return ImageFont.load_default(size=size)
            except TypeError:  # anciens Pillow : pas de paramètre size
                return ImageFont.load_default()

    # ------------------------------------------------------------------
    @staticmethod
    def _wrap_text(
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        max_width: int,
        draw: ImageDraw.ImageDraw,
    ) -> list[str]:
        """Découpe le texte en lignes qui tiennent dans ``max_width``.

        Respecte les mots : ne coupe jamais au milieu d'un mot, sauf si un
        mot seul est plus large que la bulle (cas limite : il est alors
        placé sur sa propre ligne et débordera légèrement).
        """
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            width = draw.textlength(candidate, font=font)
            if width <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines

    def _layout_fits(
        self,
        text: str,
        font_size: int,
        box_w: int,
        box_h: int,
        draw: ImageDraw.ImageDraw,
    ) -> list[str] | None:
        """Teste si le texte tient à cette taille ; retourne les lignes si oui."""
        font = self._load_font(font_size)
        lines = self._wrap_text(text, font, box_w, draw)
        if not lines:
            return None
        line_height = font_size * (1 + LINE_SPACING)
        total_height = line_height * len(lines)
        widest = max(draw.textlength(line, font=font) for line in lines)
        if total_height <= box_h and widest <= box_w:
            return lines
        return None

    # ------------------------------------------------------------------
    def render(self, image: np.ndarray, bbox: tuple[int, int, int, int], text: str) -> np.ndarray:
        """Dessine ``text`` centré dans la bulle délimitée par ``bbox``.

        Args:
            image: page complète en BGR.
            bbox: (x, y, largeur, hauteur) de la bulle.
            text: texte traduit à insérer.

        Returns:
            La page modifiée (BGR). L'image d'entrée n'est pas modifiée.
        """
        text = " ".join(text.split())  # normalise les espaces
        if not text:
            return image

        x, y, w, h = bbox
        pad_x, pad_y = int(w * PADDING_RATIO), int(h * PADDING_RATIO)
        box_w, box_h = max(w - 2 * pad_x, 1), max(h - 2 * pad_y, 1)

        pil_image = Image.fromarray(image[:, :, ::-1])  # BGR -> RGB
        draw = ImageDraw.Draw(pil_image)

        # Recherche dichotomique de la plus grande taille qui tient
        best_size, best_lines = MIN_FONT_SIZE, None
        low, high = MIN_FONT_SIZE, MAX_FONT_SIZE
        while low <= high:
            mid = (low + high) // 2
            lines = self._layout_fits(text, mid, box_w, box_h, draw)
            if lines is not None:
                best_size, best_lines = mid, lines
                low = mid + 1
            else:
                high = mid - 1
        if best_lines is None:  # même la taille minimale déborde : on force
            best_lines = self._wrap_text(text, self._load_font(MIN_FONT_SIZE), box_w, draw)

        font = self._load_font(best_size)
        line_height = best_size * (1 + LINE_SPACING)
        block_height = line_height * len(best_lines)
        start_y = y + pad_y + max((box_h - block_height) / 2, 0)

        for i, line in enumerate(best_lines):
            line_width = draw.textlength(line, font=font)
            line_x = x + pad_x + max((box_w - line_width) / 2, 0)
            line_y = start_y + i * line_height
            draw.text((line_x, line_y), line, font=font, fill=(0, 0, 0))

        return np.array(pil_image)[:, :, ::-1].copy()  # RGB -> BGR
