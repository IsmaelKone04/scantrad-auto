"""Paires de langues supportées — configuration statique.

Décision d'architecture : le cahier des charges prévoyait une table
``language_pairs`` + script de seed. Ces données ne sont jamais modifiées
par l'utilisateur : ce sont des *capacités* du logiciel, pas des données.
Les mettre dans le code supprime la table, le seed et une classe d'erreurs
(« j'ai oublié de lancer le seed »).
"""

from __future__ import annotations

from typing import TypedDict

from core.config import get_settings


class LanguagePair(TypedDict):
    """Une combinaison source → cible proposée à l'utilisateur."""

    id: str
    source_lang: str
    target_lang: str
    label: str
    engines: list[str]


def supported_pairs() -> list[LanguagePair]:
    """Retourne les paires disponibles, avec les moteurs utilisables.

    Le moteur ``deepl`` n'est proposé que si une clé API est configurée.
    ``helsinki`` (MarianMT, 100 % local et gratuit) est toujours disponible.
    """
    engines = ["helsinki"]
    if get_settings().deepl_api_key:
        engines.append("deepl")

    return [
        {"id": "zh-fr", "source_lang": "zh", "target_lang": "fr",
         "label": "Chinois → Français", "engines": engines},
        {"id": "zh-en", "source_lang": "zh", "target_lang": "en",
         "label": "Chinois → Anglais", "engines": engines},
        {"id": "en-fr", "source_lang": "en", "target_lang": "fr",
         "label": "Anglais → Français", "engines": engines},
    ]


def is_pair_supported(source_lang: str, target_lang: str) -> bool:
    return any(
        p["source_lang"] == source_lang and p["target_lang"] == target_lang
        for p in supported_pairs()
    )
