"""Étape 4 — Traduction des textes extraits.

Deux moteurs :
- ``helsinki`` (défaut) : modèles MarianMT de Helsinki-NLP, 100 % locaux et
  gratuits. Il n'existe pas de modèle direct zh→fr fiable : on pivote alors
  automatiquement par l'anglais (zh→en puis en→fr), technique standard en
  traduction automatique.
- ``deepl`` (optionnel) : meilleure qualité, nécessite une clé API
  (le plan gratuit — 500 000 caractères/mois — suffit largement).
"""

from __future__ import annotations

import logging
from typing import Any

from core.config import get_settings

logger = logging.getLogger(__name__)

# Modèles MarianMT directs disponibles et éprouvés
MARIAN_MODELS: dict[tuple[str, str], str] = {
    ("zh", "en"): "Helsinki-NLP/opus-mt-zh-en",
    ("en", "fr"): "Helsinki-NLP/opus-mt-en-fr",
    ("en", "zh"): "Helsinki-NLP/opus-mt-en-zh",
    ("fr", "en"): "Helsinki-NLP/opus-mt-fr-en",
}

# Codes DeepL
DEEPL_TARGETS = {"fr": "FR", "en": "EN-US", "zh": "ZH"}
DEEPL_SOURCES = {"fr": "FR", "en": "EN", "zh": "ZH"}

_BATCH_SIZE = 16


class TranslatorError(Exception):
    """Erreur de traduction (modèle indisponible, API en échec…)."""


class Translator:
    """Traduit des lots de textes d'une langue source vers une langue cible."""

    def __init__(self, source_lang: str, target_lang: str, engine: str = "helsinki") -> None:
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.engine = engine
        self._pipes: list[Any] | None = None  # pipeline(s) MarianMT, chargés paresseusement
        self._deepl: Any = None

    # ------------------------------------------------------------------
    # Chargement paresseux des modèles
    # ------------------------------------------------------------------
    @staticmethod
    def _load_marian(model_name: str) -> Any:
        """Charge un modèle MarianMT en pipeline HuggingFace."""
        from transformers import MarianMTModel, MarianTokenizer, pipeline

        logger.info("Chargement du modèle de traduction : %s", model_name)
        tokenizer = MarianTokenizer.from_pretrained(model_name)
        model = MarianMTModel.from_pretrained(model_name)
        return pipeline("translation", model=model, tokenizer=tokenizer, max_length=512)

    def _ensure_engine(self) -> None:
        if self.engine == "deepl":
            if self._deepl is None:
                api_key = get_settings().deepl_api_key
                if not api_key:
                    raise TranslatorError("Clé API DeepL absente (SCANTRAD_DEEPL_API_KEY).")
                import deepl

                self._deepl = deepl.Translator(api_key)
            return

        if self._pipes is None:
            direct = MARIAN_MODELS.get((self.source_lang, self.target_lang))
            if direct:
                self._pipes = [self._load_marian(direct)]
            else:
                # Pivot par l'anglais : source→en, puis en→cible
                step1 = MARIAN_MODELS.get((self.source_lang, "en"))
                step2 = MARIAN_MODELS.get(("en", self.target_lang))
                if not step1 or not step2:
                    raise TranslatorError(
                        f"Aucun chemin de traduction {self.source_lang}→{self.target_lang}"
                    )
                logger.info(
                    "Pas de modèle direct %s→%s : pivot par l'anglais",
                    self.source_lang, self.target_lang,
                )
                self._pipes = [self._load_marian(step1), self._load_marian(step2)]

    # ------------------------------------------------------------------
    # Traduction
    # ------------------------------------------------------------------
    def translate_batch(self, texts: list[str]) -> list[str]:
        """Traduit une liste de textes, en préservant taille et positions.

        Les textes vides restent vides sans passer par le moteur (économie
        de calcul et d'API). La liste retournée a exactement la même taille
        que l'entrée.
        """
        non_empty = [(i, t) for i, t in enumerate(texts) if t.strip()]
        output = [""] * len(texts)
        if not non_empty:
            return output

        self._ensure_engine()
        inputs = [t for _, t in non_empty]

        if self.engine == "deepl":
            translated = self._translate_deepl(inputs)
        else:
            translated = self._translate_marian(inputs)

        for (position, _), text in zip(non_empty, translated, strict=True):
            output[position] = text
        return output

    def _translate_marian(self, texts: list[str]) -> list[str]:
        """Traduction locale MarianMT, par lots, avec pivot éventuel."""
        assert self._pipes is not None
        current = texts
        for pipe in self._pipes:  # 1 étape (direct) ou 2 (pivot)
            results: list[str] = []
            for start in range(0, len(current), _BATCH_SIZE):
                batch = current[start : start + _BATCH_SIZE]
                try:
                    outputs = pipe(batch)
                except Exception as exc:
                    raise TranslatorError(f"Échec MarianMT : {exc}") from exc
                results.extend(o["translation_text"].strip() for o in outputs)
            current = results
        return current

    def _translate_deepl(self, texts: list[str]) -> list[str]:
        """Traduction via l'API DeepL (un seul appel pour tout le lot)."""
        try:
            results = self._deepl.translate_text(
                texts,
                source_lang=DEEPL_SOURCES.get(self.source_lang),
                target_lang=DEEPL_TARGETS[self.target_lang],
            )
        except Exception as exc:
            raise TranslatorError(f"Échec DeepL : {exc}") from exc
        if not isinstance(results, list):
            results = [results]
        return [r.text.strip() for r in results]
