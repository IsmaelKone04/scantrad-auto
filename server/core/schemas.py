"""Schémas Pydantic v2 : contrats d'entrée/sortie de l'API REST."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Types littéraux partagés
OutputFormat = Literal["cbz", "pdf"]
EngineName = Literal["helsinki", "deepl"]


class ChapterOut(BaseModel):
    """Chapitre tel qu'exposé par l'API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    file_format: str
    page_count: int | None
    status: str
    uploaded_at: datetime


class JobOut(BaseModel):
    """Job de traduction, avec sa progression."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    chapter_id: str
    source_lang: str
    target_lang: str
    translation_engine: str
    output_format: str
    status: str
    progress_pct: int
    current_step: str
    error_message: str | None
    result_size_bytes: int | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class ChapterDetailOut(ChapterOut):
    """Chapitre + historique de ses jobs."""

    jobs: list[JobOut]


class JobCreateIn(BaseModel):
    """Corps de la requête de création d'un job de traduction."""

    chapter_id: str
    source_lang: str = Field(min_length=2, max_length=8)
    target_lang: str = Field(min_length=2, max_length=8)
    translation_engine: EngineName = "helsinki"
    output_format: OutputFormat = "cbz"


class LanguagePairOut(BaseModel):
    id: str
    source_lang: str
    target_lang: str
    label: str
    engines: list[str]


class PageCountOut(BaseModel):
    count: int


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str
