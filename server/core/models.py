"""Modèles SQLAlchemy — le schéma tient en deux tables.

Simplifications assumées par rapport au cahier des charges initial :
- ``User`` supprimé : outil mono-utilisateur (protection optionnelle par jeton).
- ``LanguagePair`` supprimé : les paires supportées sont de la configuration
  statique (voir ``core/languages.py``), pas des données utilisateur.
- ``TranslatedChapter`` fusionné dans ``TranslationJob`` : un job produit au
  plus un résultat (relation 1-1), inutile de payer une jointure.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(UTC)


# Statuts possibles (stockés en texte : lisible, portable, suffisant en SQLite)
CHAPTER_STATUSES = ("uploaded", "error")
JOB_STATUSES = ("pending", "running", "done", "error")
FILE_FORMATS = ("cbz", "zip", "pdf")


class Chapter(Base):
    """Un chapitre uploadé par l'utilisateur (fichier CBZ/ZIP ou PDF)."""

    __tablename__ = "chapters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(8), nullable=False)  # cbz | zip | pdf
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="uploaded")
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    jobs: Mapped[list[TranslationJob]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="TranslationJob.created_at.desc()",
    )


class TranslationJob(Base):
    """Un travail de traduction d'un chapitre vers une langue cible.

    Fait aussi office de file d'attente : le worker réclame les jobs
    ``pending`` directement en base (voir ``worker/runner.py``), ce qui
    remplace Celery + Redis sans perte fonctionnelle pour un usage personnel.
    """

    __tablename__ = "translation_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    chapter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )

    source_lang: Mapped[str] = mapped_column(String(8), nullable=False)  # ex. 'zh'
    target_lang: Mapped[str] = mapped_column(String(8), nullable=False)  # ex. 'fr'
    translation_engine: Mapped[str] = mapped_column(String(16), nullable=False, default="helsinki")
    output_format: Mapped[str] = mapped_column(String(8), nullable=False, default="cbz")

    # File d'attente / progression
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_step: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Résultat (ex-table TranslatedChapter, fusionnée ici)
    result_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    result_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    chapter: Mapped[Chapter] = relationship(back_populates="jobs")
