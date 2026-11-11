"""Accès à la base de données SQLite via SQLAlchemy 2.x (mode sync).

Pourquoi SQLite et pas PostgreSQL ?
- Usage mono-utilisateur auto-hébergé : volume d'écritures très faible.
- Zéro service supplémentaire, zéro configuration, sauvegarde = copier un fichier.
- Le mode WAL (Write-Ahead Logging) permet des lectures concurrentes
  pendant qu'un processus écrit : parfait pour le duo API + worker.

Pourquoi sync et pas asyncpg/async ?
- Le driver SQLite est intrinsèquement synchrone ; l'async n'apporterait
  que de la complexité sans gain de performance ici.
"""

from __future__ import annotations

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Classe de base déclarative pour tous les modèles SQLAlchemy."""


# Singletons paresseux (créés au premier usage, après chargement de la config)
_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _configure_sqlite(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
    """PRAGMAs appliqués à chaque connexion SQLite.

    - WAL : lectures concurrentes pendant les écritures (API + worker).
    - busy_timeout : attend au lieu d'échouer si la base est momentanément verrouillée.
    - foreign_keys : SQLite ne les applique pas par défaut !
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=10000")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def get_engine() -> Engine:
    """Retourne le moteur SQLAlchemy (créé au premier appel)."""
    global _engine
    if _engine is None:
        settings = get_settings()
        settings.ensure_dirs()
        _engine = create_engine(
            f"sqlite:///{settings.db_path}",
            # FastAPI peut servir une requête depuis n'importe quel thread
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )
        event.listen(_engine, "connect", _configure_sqlite)
        logger.info("Moteur SQLite initialisé : %s", settings.db_path)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """Dépendance FastAPI : fournit une session et la ferme proprement."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def create_all() -> None:
    """Crée les tables manquantes (idempotent). Appelé au démarrage."""
    # Importé ici pour enregistrer les modèles sur Base.metadata
    from core import models  # noqa: F401

    Base.metadata.create_all(get_engine())


def reset_state_for_tests() -> None:
    """Réinitialise les singletons (utilisé par la suite de tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
