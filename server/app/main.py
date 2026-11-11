"""Point d'entrée FastAPI.

Rôles :
1. API REST sous ``/api/...``.
2. Service du frontend React compilé (``web/dist``) : même origine que
   l'API, donc pas de CORS ni de proxy en production — un conteneur en moins.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import routes_chapters, routes_jobs, routes_meta
from core.config import get_settings
from core.db import create_all

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)

# Frontend compilé : copié à cet endroit par le Dockerfile (étape webbuild)
WEB_DIST = Path(__file__).resolve().parent.parent / "webdist"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Démarrage : répertoires de données + création des tables (idempotent)."""
    settings = get_settings()
    settings.ensure_dirs()
    create_all()
    logger.info("Scantrad Auto démarré — données dans %s", settings.data_dir)
    yield


app = FastAPI(
    title="Scantrad Auto",
    version=routes_meta.APP_VERSION,
    description="Traduction automatisée de manhua/manhwa : OCR, traduction, inpainting.",
    lifespan=lifespan,
)

# CORS : inutile en production (même origine). Activable pour un frontend
# hébergé ailleurs via SCANTRAD_CORS_ORIGINS.
_cors = get_settings().cors_origin_list
if _cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(routes_meta.router)
app.include_router(routes_chapters.router)
app.include_router(routes_jobs.router)

# ---------------------------------------------------------------------------
# Frontend statique (SPA React) — uniquement si le build existe
# ---------------------------------------------------------------------------
if WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(request: Request, full_path: str) -> FileResponse:
        """Toute route non-API renvoie l'index de la SPA (routage côté client)."""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Route API inconnue.")
        candidate = (WEB_DIST / full_path).resolve()
        # Fichier statique réel (favicon, manifest…) — jamais hors de webdist
        if (
            full_path
            and candidate.is_file()
            and candidate.is_relative_to(WEB_DIST.resolve())
        ):
            return FileResponse(candidate)
        return FileResponse(WEB_DIST / "index.html")
else:  # Mode développement : l'UI tourne sur le serveur Vite (port 5173)
    logger.info("Frontend non compilé (web/dist absent) — API seule.")
