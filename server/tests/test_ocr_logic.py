"""Tests de la logique OCR pure (réordonnancement vertical) — sans PaddleOCR."""

from __future__ import annotations

from worker.ocr_engine import OCREngine, OCRLine


def box(x: float, y: float, w: float, h: float) -> list[list[float]]:
    """Construit une boîte à 4 points (format PaddleOCR) depuis x,y,w,h."""
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def test_vertical_layout_detection() -> None:
    # Colonnes étroites et hautes -> vertical
    vertical = [OCRLine(box(100, 0, 20, 80), "一"), OCRLine(box(60, 0, 20, 80), "二")]
    assert OCREngine._is_vertical_layout(vertical) is True

    # Lignes larges et basses -> horizontal
    horizontal = [OCRLine(box(0, 0, 100, 20), "hello"), OCRLine(box(0, 30, 100, 20), "world")]
    assert OCREngine._is_vertical_layout(horizontal) is False

    # Une seule ligne : jamais considéré vertical
    assert OCREngine._is_vertical_layout([OCRLine(box(0, 0, 10, 80), "一")]) is False


def test_reorder_vertical_right_to_left() -> None:
    """Le chinois vertical se lit colonne par colonne, de droite à gauche,
    et de haut en bas dans chaque colonne."""
    lines = [
        # Colonne de gauche (x=10) : lue EN DERNIER
        OCRLine(box(10, 0, 20, 40), "三"),
        OCRLine(box(10, 50, 20, 40), "四"),
        # Colonne de droite (x=100) : lue EN PREMIER
        OCRLine(box(100, 50, 20, 40), "二"),
        OCRLine(box(100, 0, 20, 40), "一"),
    ]
    assert OCREngine._reorder_vertical_text(lines) == "一二三四"


def test_reorder_groups_columns_by_proximity() -> None:
    """Des centres X légèrement décalés restent dans la même colonne
    (tolérance = largeur médiane des boîtes)."""
    lines = [
        OCRLine(box(102, 0, 20, 40), "一"),   # colonne droite, léger décalage
        OCRLine(box(98, 50, 20, 40), "二"),   # même colonne malgré x différent
        OCRLine(box(10, 0, 20, 40), "三"),
    ]
    assert OCREngine._reorder_vertical_text(lines) == "一二三"


def test_unsupported_ocr_language() -> None:
    import pytest

    with pytest.raises(ValueError):
        OCREngine("jp")
