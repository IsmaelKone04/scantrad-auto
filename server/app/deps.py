"""Dépendances FastAPI transverses (authentification optionnelle)."""

from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Query, status

from core.config import get_settings


def require_token(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> None:
    """Protection par jeton, optionnelle.

    - Si ``SCANTRAD_ACCESS_TOKEN`` est vide (défaut) : accès libre, usage local.
    - Sinon : le jeton doit être fourni soit dans l'en-tête
      ``Authorization: Bearer <jeton>``, soit en paramètre ``?token=`` —
      ce dernier est nécessaire pour les balises ``<img>`` du lecteur,
      qui ne peuvent pas envoyer d'en-têtes.

    La comparaison utilise ``hmac.compare_digest`` (temps constant) pour
    éviter les attaques par mesure du temps de réponse.
    """
    expected = get_settings().access_token
    if not expected:
        return  # application ouverte

    provided = token or ""
    if authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:]

    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton d'accès manquant ou invalide.",
        )
