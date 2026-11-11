"""Tests de la logique du traducteur — sans charger de modèle réel."""

from __future__ import annotations

import pytest

from worker.translator import Translator, TranslatorError


class FakePipe:
    """Doublure d'un pipeline HuggingFace de traduction."""

    def __init__(self, prefix: str) -> None:
        self.prefix = prefix
        self.calls: list[list[str]] = []

    def __call__(self, batch: list[str]) -> list[dict[str, str]]:
        self.calls.append(list(batch))
        return [{"translation_text": f"{self.prefix}({t})"} for t in batch]


def test_empty_texts_bypass_engine() -> None:
    """Une liste de textes vides ne doit déclencher AUCUN chargement de modèle."""
    translator = Translator("zh", "fr")
    assert translator.translate_batch(["", "   ", ""]) == ["", "", ""]
    assert translator._pipes is None  # rien n'a été chargé


def test_positions_preserved_with_mixed_empties() -> None:
    translator = Translator("zh", "en")
    translator._pipes = [FakePipe("EN")]  # injecte la doublure

    result = translator.translate_batch(["你好", "", "再见"])
    assert result == ["EN(你好)", "", "EN(再见)"]


def test_pivot_two_steps() -> None:
    """zh→fr sans modèle direct : pivot zh→en puis en→fr."""
    translator = Translator("zh", "fr")
    step1, step2 = FakePipe("EN"), FakePipe("FR")
    translator._pipes = [step1, step2]

    result = translator.translate_batch(["你好"])
    assert result == ["FR(EN(你好))"]
    assert step1.calls == [["你好"]]
    assert step2.calls == [["EN(你好)"]]


def test_batching() -> None:
    """Les lots dépassant la taille maximale sont découpés."""
    from worker import translator as translator_module

    translator = Translator("en", "fr")
    pipe = FakePipe("FR")
    translator._pipes = [pipe]

    texts = [f"t{i}" for i in range(translator_module._BATCH_SIZE + 3)]
    result = translator.translate_batch(texts)
    assert len(result) == len(texts)
    assert len(pipe.calls) == 2  # 16 + 3


def test_deepl_requires_key(isolated_env) -> None:
    translator = Translator("zh", "fr", engine="deepl")
    with pytest.raises(TranslatorError):
        translator.translate_batch(["你好"])
