"""Tests du module core.files : extraction, comptage, lecture de pages."""

from __future__ import annotations

from pathlib import Path

import pytest

from core import files
from tests.conftest import make_cbz_bytes, make_pdf_bytes


def test_detect_format() -> None:
    assert files.detect_format("chap1.cbz") == "cbz"
    assert files.detect_format("Chap 2.PDF") == "pdf"
    assert files.detect_format("archive.zip") == "zip"
    with pytest.raises(files.ChapterFileError):
        files.detect_format("virus.exe")
    with pytest.raises(files.ChapterFileError):
        files.detect_format("sans_extension")


def test_natural_sort() -> None:
    names = ["page10.png", "page2.png", "page1.png"]
    assert sorted(names, key=files.natural_sort_key) == ["page1.png", "page2.png", "page10.png"]


def test_count_and_extract_cbz(tmp_path: Path) -> None:
    src = tmp_path / "chap.cbz"
    src.write_bytes(make_cbz_bytes(page_count=4))

    assert files.count_pages(src, "cbz") == 4  # le .txt est ignoré

    out = files.extract_images(src, "cbz", tmp_path / "out")
    assert len(out) == 4
    assert [p.name for p in out] == ["0001.png", "0002.png", "0003.png", "0004.png"]
    assert all(p.is_file() for p in out)


def test_count_and_extract_pdf(tmp_path: Path) -> None:
    src = tmp_path / "chap.pdf"
    src.write_bytes(make_pdf_bytes(page_count=3))

    assert files.count_pages(src, "pdf") == 3

    out = files.extract_images(src, "pdf", tmp_path / "out", dpi=72)
    assert len(out) == 3
    assert all(p.suffix == ".png" for p in out)


def test_corrupt_file_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.cbz"
    bad.write_bytes(b"ceci n'est pas un zip")
    with pytest.raises(files.ChapterFileError):
        files.count_pages(bad, "cbz")


def test_read_page_cbz(tmp_path: Path) -> None:
    src = tmp_path / "chap.cbz"
    src.write_bytes(make_cbz_bytes(page_count=2))

    data, mime = files.read_page(src, "cbz", 0)
    assert mime == "image/png"
    assert data.startswith(b"\x89PNG")

    with pytest.raises(files.ChapterFileError):
        files.read_page(src, "cbz", 99)


def test_read_page_pdf(tmp_path: Path) -> None:
    src = tmp_path / "chap.pdf"
    src.write_bytes(make_pdf_bytes(page_count=1))

    data, mime = files.read_page(src, "pdf", 0)
    assert mime == "image/jpeg"
    assert data[:2] == b"\xff\xd8"  # magic JPEG


def test_zip_slip_protection(tmp_path: Path) -> None:
    """Une archive avec un chemin malveillant ne doit rien écrire hors du dossier cible."""
    import zipfile

    src = tmp_path / "evil.cbz"
    with zipfile.ZipFile(src, "w") as z:
        from tests.conftest import make_image_bytes

        z.writestr("../../escape.png", make_image_bytes())

    out_dir = tmp_path / "sandbox" / "out"
    extracted = files.extract_images(src, "cbz", out_dir)
    # L'image est extraite mais SOUS un nom contrôlé, dans le dossier cible
    assert len(extracted) == 1
    assert extracted[0].parent == out_dir
    assert not (tmp_path / "escape.png").exists()
