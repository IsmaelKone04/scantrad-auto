"""Routes utilitaires : santé du service et langues supportées."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.deps import require_token
from core import languages
from core.schemas import HealthOut, LanguagePairOut

router = APIRouter(prefix="/api", tags=["meta"])

APP_VERSION = "1.0.0"


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    """Sonde de vie (healthcheck Docker) — volontairement sans authentification."""
    return HealthOut(status="ok", version=APP_VERSION)


@router.get(
    "/languages",
    response_model=list[LanguagePairOut],
    dependencies=[Depends(require_token)],
)
def list_languages() -> list[languages.LanguagePair]:
    """Paires de langues disponibles et moteurs utilisables pour chacune."""
    return languages.supported_pairs()
