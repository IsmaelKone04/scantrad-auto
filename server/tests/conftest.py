"""Fixtures partagées : environnement isolé (répertoire temporaire + BDD neuve)."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from core.config import get_settings
from core.db import create_all, get_session_factory, reset_state_for_tests


@pytest.fixture(autouse=True)
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Chaque test travaille dans un répertoire de données jetable,
    avec une base SQLite vierge et une configuration par défaut."""
    monkeypatch.setenv("SCANTRAD_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("SCANTRAD_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("SCANTRAD_DEEPL_API_KEY", raising=False)
    get_settings.cache_clear()
    reset_state_for_tests()
    yield tmp_path
    get_settings.cache_clear()
    reset_state_for_tests()


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Client HTTP de test contre l'application FastAPI complète."""
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def session_factory():
    create_all()
    return get_session_factory()


# ---------------------------------------------------------------------------
# Générateurs de fichiers d'essai
# ---------------------------------------------------------------------------

def make_image_bytes(width: int = 120, height: int = 180, color: str = "white") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format="PNG")
    return buffer.getvalue()


def make_cbz_bytes(page_count: int = 3) -> bytes:
    """Construit un CBZ minimal en mémoire (pages PNG blanches)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for i in range(1, page_count + 1):
            archive.writestr(f"page{i}.png", make_image_bytes())
        archive.writestr("notes.txt", b"pas une image")  # doit etre ignore
    return buffer.getvalue()


def make_pdf_bytes(page_count: int = 2) -> bytes:
    """Construit un PDF multi-pages via Pillow."""
    pages = [Image.new("RGB", (120, 180), "white") for _ in range(page_count)]
    buffer = io.BytesIO()
    pages[0].save(buffer, format="PDF", save_all=True, append_images=pages[1:])
    return buffer.getvalue()


@pytest.fixture
def cbz_bytes() -> bytes:
    return make_cbz_bytes()


@pytest.fixture
def pdf_bytes() -> bytes:
    return make_pdf_bytes()
