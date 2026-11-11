"""Tests de l'orchestrateur du pipeline, avec des doublures légères.

Aucun modèle IA n'est chargé : on vérifie l'enchaînement des étapes,
la progression, la robustesse aux erreurs partielles et l'assemblage réel.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from worker.assembler import Assembler
from worker.pipeline import TranslationPipeline
from worker.types import Bubble

# --- Doublures -------------------------------------------------------------

class FakeDetector:
    """Détecte une bulle fixe au centre de chaque page."""

    def detect(self, image: np.ndarray) -> list[Bubble]:
        h, w = image.shape[:2]
        bw, bh = w // 2, h // 4
        x, y = w // 4, h // 8
        crop = image[y : y + bh, x : x + bw].copy()
        mask = np.full((bh, bw), 255, dtype=np.uint8)
        return [Bubble(bbox=(x, y, bw, bh), crop=crop, mask=mask, confidence=0.9)]


class FakeOCR:
    def recognize(self, crop: np.ndarray) -> str:
        return "你好"


class FakeTranslator:
    def __init__(self) -> None:
        self.received: list[list[str]] = []

    def translate_batch(self, texts: list[str]) -> list[str]:
        self.received.append(list(texts))
        return [f"BONJOUR-{i}" if t else "" for i, t in enumerate(texts)]


class FakeInpainter:
    def clean(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        return np.full_like(image, 255)  # blanchit la zone


class FakeRenderer:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def render(self, image: np.ndarray, bbox, text: str) -> np.ndarray:
        self.calls.append(text)
        return image


class FailingDetector:
    def detect(self, image: np.ndarray) -> list[Bubble]:
        raise RuntimeError("boom")


# --- Helpers ---------------------------------------------------------------

def make_pages(tmp_path: Path, count: int = 2) -> list[Path]:
    paths = []
    for i in range(count):
        p = tmp_path / f"{i:04d}.png"
        Image.new("RGB", (100, 160), "gray").save(p)
        paths.append(p)
    return paths


def build_pipeline(translator=None, renderer=None, detector=None) -> TranslationPipeline:
    return TranslationPipeline(
        detector=detector or FakeDetector(),
        ocr=FakeOCR(),
        translator=translator or FakeTranslator(),
        inpainter=FakeInpainter(),
        renderer=renderer or FakeRenderer(),
        assembler=Assembler(),
    )


# --- Tests -----------------------------------------------------------------

def test_pipeline_produces_cbz(tmp_path: Path) -> None:
    pages = make_pages(tmp_path, count=3)
    translator = FakeTranslator()
    renderer = FakeRenderer()
    pipeline = build_pipeline(translator=translator, renderer=renderer)

    progress: list[tuple[int, str]] = []
    out = pipeline.run(
        pages, tmp_path / "out.cbz", "cbz",
        on_progress=lambda pct, step: progress.append((pct, step)),
    )

    assert out.is_file()
    with zipfile.ZipFile(out) as z:
        assert len(z.namelist()) == 3

    # Une seule traduction par lot pour tout le chapitre (3 bulles)
    assert len(translator.received) == 1
    assert translator.received[0] == ["你好"] * 3
    assert len(renderer.calls) == 3

    # La progression est monotone et finit à 100
    pcts = [p for p, _ in progress]
    assert pcts == sorted(pcts)
    assert pcts[-1] == 100
    assert {s for _, s in progress} >= {"extract", "detect_ocr", "translate", "render", "assemble"}


def test_pipeline_produces_pdf(tmp_path: Path) -> None:
    pages = make_pages(tmp_path, count=2)
    out = build_pipeline().run(pages, tmp_path / "out.pdf", "pdf", on_progress=lambda *_: None)
    assert out.is_file()
    assert out.read_bytes()[:5] == b"%PDF-"


def test_pipeline_survives_detector_failure(tmp_path: Path) -> None:
    """Un détecteur qui plante ne fait pas échouer le chapitre :
    les pages ressortent telles quelles."""
    pages = make_pages(tmp_path, count=2)
    out = build_pipeline(detector=FailingDetector()).run(
        pages, tmp_path / "out.cbz", "cbz", on_progress=lambda *_: None
    )
    assert out.is_file()
    with zipfile.ZipFile(out) as z:
        assert len(z.namelist()) == 2


def test_assembler_rejects_empty() -> None:
    with pytest.raises(ValueError):
        Assembler.assemble([], Path("x.cbz"), "cbz")


def test_assembler_rejects_unknown_format(tmp_path: Path) -> None:
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    with pytest.raises(ValueError):
        Assembler.assemble([img], tmp_path / "x.rar", "rar")
