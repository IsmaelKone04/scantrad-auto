"""Tests de l'API /api/chapters (upload, liste, détail, suppression, pages)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _upload(client: TestClient, data: bytes, name: str = "chapitre.cbz") -> dict:
    response = client.post("/api/chapters", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    return response.json()


def test_upload_cbz(client: TestClient, cbz_bytes: bytes) -> None:
    chapter = _upload(client, cbz_bytes)
    assert chapter["file_format"] == "cbz"
    assert chapter["page_count"] == 3
    assert chapter["status"] == "uploaded"
    assert chapter["original_filename"] == "chapitre.cbz"


def test_upload_pdf(client: TestClient, pdf_bytes: bytes) -> None:
    chapter = _upload(client, pdf_bytes, name="chap.pdf")
    assert chapter["file_format"] == "pdf"
    assert chapter["page_count"] == 2


def test_upload_rejects_bad_extension(client: TestClient) -> None:
    response = client.post("/api/chapters", files={"file": ("x.exe", b"data")})
    assert response.status_code == 400


def test_upload_rejects_corrupt_archive(client: TestClient) -> None:
    response = client.post("/api/chapters", files={"file": ("x.cbz", b"pas un zip")})
    assert response.status_code == 400


def test_upload_rejects_empty_file(client: TestClient) -> None:
    response = client.post("/api/chapters", files={"file": ("x.cbz", b"")})
    assert response.status_code == 400


def test_list_and_detail(client: TestClient, cbz_bytes: bytes) -> None:
    chapter = _upload(client, cbz_bytes)

    listing = client.get("/api/chapters").json()
    assert [c["id"] for c in listing] == [chapter["id"]]

    detail = client.get(f"/api/chapters/{chapter['id']}").json()
    assert detail["id"] == chapter["id"]
    assert detail["jobs"] == []

    assert client.get("/api/chapters/inconnu").status_code == 404


def test_original_pages(client: TestClient, cbz_bytes: bytes) -> None:
    chapter = _upload(client, cbz_bytes)

    count = client.get(f"/api/chapters/{chapter['id']}/pages").json()
    assert count["count"] == 3

    page = client.get(f"/api/chapters/{chapter['id']}/pages/0")
    assert page.status_code == 200
    assert page.headers["content-type"] == "image/png"

    assert client.get(f"/api/chapters/{chapter['id']}/pages/99").status_code == 404


def test_delete_chapter(client: TestClient, cbz_bytes: bytes) -> None:
    chapter = _upload(client, cbz_bytes)
    assert client.delete(f"/api/chapters/{chapter['id']}").status_code == 204
    assert client.get(f"/api/chapters/{chapter['id']}").status_code == 404
    assert client.get("/api/chapters").json() == []


def test_access_token_protection(
    monkeypatch, cbz_bytes: bytes
) -> None:
    """Avec un jeton configuré : 401 sans jeton, 200 avec (header ou query)."""
    import pytest  # noqa: F401

    from core.config import get_settings

    monkeypatch.setenv("SCANTRAD_ACCESS_TOKEN", "sesame")
    get_settings.cache_clear()

    from app.main import app

    with TestClient(app) as client:
        assert client.get("/api/chapters").status_code == 401
        assert client.get("/api/health").status_code == 200  # healthcheck toujours ouvert

        ok = client.get("/api/chapters", headers={"Authorization": "Bearer sesame"})
        assert ok.status_code == 200
        ok_query = client.get("/api/chapters", params={"token": "sesame"})
        assert ok_query.status_code == 200
        bad = client.get("/api/chapters", headers={"Authorization": "Bearer faux"})
        assert bad.status_code == 401
