"""Tests de l'API /api/jobs : création, idempotence, filtres, téléchargement."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from core.db import get_session_factory
from core.models import TranslationJob
from tests.conftest import make_cbz_bytes


def _upload(client: TestClient) -> str:
    response = client.post("/api/chapters", files={"file": ("c.cbz", make_cbz_bytes())})
    assert response.status_code == 201
    return response.json()["id"]


def _create_job(client: TestClient, chapter_id: str, **overrides) -> dict:
    payload = {
        "chapter_id": chapter_id,
        "source_lang": "zh",
        "target_lang": "fr",
        "translation_engine": "helsinki",
        "output_format": "cbz",
    }
    payload.update(overrides)
    response = client.post("/api/jobs", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_job(client: TestClient) -> None:
    chapter_id = _upload(client)
    job = _create_job(client, chapter_id)
    assert job["status"] == "pending"
    assert job["progress_pct"] == 0
    assert job["source_lang"] == "zh"


def test_job_idempotence(client: TestClient) -> None:
    """Deux demandes identiques ne créent qu'un seul job."""
    chapter_id = _upload(client)
    first = _create_job(client, chapter_id)
    second = _create_job(client, chapter_id)
    assert first["id"] == second["id"]

    # Mais une demande différente (autre format) crée bien un nouveau job
    third = _create_job(client, chapter_id, output_format="pdf")
    assert third["id"] != first["id"]


def test_create_job_validations(client: TestClient) -> None:
    chapter_id = _upload(client)

    missing = client.post("/api/jobs", json={
        "chapter_id": "inexistant", "source_lang": "zh", "target_lang": "fr",
    })
    assert missing.status_code == 404

    bad_pair = client.post("/api/jobs", json={
        "chapter_id": chapter_id, "source_lang": "fr", "target_lang": "zh",
    })
    assert bad_pair.status_code == 400

    no_deepl = client.post("/api/jobs", json={
        "chapter_id": chapter_id, "source_lang": "zh", "target_lang": "fr",
        "translation_engine": "deepl",
    })
    assert no_deepl.status_code == 400  # pas de clé API configurée


def test_list_jobs_filters(client: TestClient) -> None:
    chapter_id = _upload(client)
    job = _create_job(client, chapter_id)

    all_jobs = client.get("/api/jobs").json()
    assert len(all_jobs) == 1

    pending = client.get("/api/jobs", params={"status_filter": "pending"}).json()
    assert [j["id"] for j in pending] == [job["id"]]

    done = client.get("/api/jobs", params={"status_filter": "done"}).json()
    assert done == []

    by_chapter = client.get("/api/jobs", params={"chapter_id": chapter_id}).json()
    assert len(by_chapter) == 1


def test_download_lifecycle(client: TestClient, tmp_path: Path) -> None:
    chapter_id = _upload(client)
    job = _create_job(client, chapter_id)

    # Pas terminé : 409
    assert client.get(f"/api/jobs/{job['id']}/download").status_code == 409

    # Simule la fin du job (comme le ferait le worker)
    result = tmp_path / "result.cbz"
    result.write_bytes(make_cbz_bytes(page_count=2))
    with get_session_factory()() as session:
        db_job = session.get(TranslationJob, job["id"])
        assert db_job is not None
        db_job.status = "done"
        db_job.progress_pct = 100
        db_job.result_path = str(result)
        db_job.result_size_bytes = result.stat().st_size
        session.commit()

    download = client.get(f"/api/jobs/{job['id']}/download")
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/vnd.comicbook+zip"
    assert "c.fr.cbz" in download.headers["content-disposition"]

    # Lecteur de la version traduite
    pages = client.get(f"/api/jobs/{job['id']}/pages").json()
    assert pages["count"] == 2
    page = client.get(f"/api/jobs/{job['id']}/pages/0")
    assert page.status_code == 200

    # Statut consultable (polling frontend)
    status = client.get(f"/api/jobs/{job['id']}").json()
    assert status["status"] == "done"
    assert status["progress_pct"] == 100


def test_languages_endpoint(client: TestClient) -> None:
    pairs = client.get("/api/languages").json()
    ids = {p["id"] for p in pairs}
    assert ids == {"zh-fr", "zh-en", "en-fr"}
    # Sans clé DeepL : seul helsinki est proposé
    assert all(p["engines"] == ["helsinki"] for p in pairs)
