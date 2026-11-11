"""Tests du rendu de texte dans les bulles (sans dépendance IA)."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from worker.text_renderer import TextRenderer


def white_page(w: int = 300, h: int = 400) -> np.ndarray:
    return np.full((h, w, 3), 255, dtype=np.uint8)


def test_render_draws_text_inside_bbox() -> None:
    renderer = TextRenderer()
    page = white_page()
    bbox = (50, 50, 200, 120)

    result = renderer.render(page, bbox, "Bonjour le monde")

    # Des pixels noirs sont apparus DANS la bulle…
    x, y, w, h = bbox
    inside = result[y : y + h, x : x + w]
    assert (inside < 128).any()
    # …et nulle part ailleurs (l'extérieur reste blanc)
    outside_mask = np.ones(result.shape[:2], dtype=bool)
    outside_mask[y : y + h, x : x + w] = False
    assert (result[outside_mask] == 255).all()


def test_render_empty_text_is_noop() -> None:
    renderer = TextRenderer()
    page = white_page()
    result = renderer.render(page, (10, 10, 100, 50), "   ")
    assert (result == page).all()


def test_render_long_text_fits() -> None:
    """Un texte long est réduit/enroulé mais reste dans la page."""
    renderer = TextRenderer()
    page = white_page()
    text = "Ceci est une très longue phrase qui doit être découpée en plusieurs lignes " * 3
    result = renderer.render(page, (20, 20, 150, 100), text)
    assert result.shape == page.shape


def test_wrap_text_respects_words() -> None:
    renderer = TextRenderer()
    img = Image.new("RGB", (10, 10))
    draw = ImageDraw.Draw(img)
    font = renderer._load_font(14)

    lines = TextRenderer._wrap_text("un deux trois quatre cinq", font, 60, draw)
    assert len(lines) >= 2
    # Aucun mot n'est coupé : la concaténation redonne la phrase
    assert " ".join(lines) == "un deux trois quatre cinq"


def test_font_fallback_when_missing(tmp_path) -> None:
    """Police absente : repli silencieux sur la police par défaut."""
    renderer = TextRenderer(font_path=tmp_path / "absente.ttf")
    page = white_page()
    result = renderer.render(page, (50, 50, 200, 100), "Test")
    assert (result < 128).any()  # le texte a bien été dessiné
