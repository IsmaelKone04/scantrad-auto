"""Configuration centralisée de l'application.

Toutes les valeurs proviennent de variables d'environnement préfixées
``SCANTRAD_`` (ou d'un fichier ``.env``), avec des défauts raisonnables :
l'application démarre sans aucune configuration.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres globaux, chargés une seule fois (singleton via lru_cache)."""

    model_config = SettingsConfigDict(
        env_prefix="SCANTRAD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Général ---
    data_dir: Path = Path("./data")
    access_token: str = ""  # vide = API ouverte (usage local)
    max_upload_mb: int = 500

    # --- Traduction ---
    deepl_api_key: str = ""

    # --- Détection de bulles ---
    bubble_model_repo: str = "ogkalu/comic-speech-bubble-detector-yolov8m"
    bubble_model_file: str = ""  # vide = auto-détection du .pt dans le dépôt
    bubble_confidence: float = 0.4

    # --- Worker ---
    worker_poll_seconds: float = 2.0
    job_max_attempts: int = 2

    # --- Rendu ---
    render_dpi: int = 200
    font_path: Path = Path(__file__).resolve().parent.parent / "worker" / "fonts" / "ComicNeue-Bold.ttf"

    # --- Réseau ---
    cors_origins: str = ""  # origines supplémentaires, séparées par des virgules

    # ----- Chemins dérivés (toujours sous data_dir) -----
    @property
    def db_path(self) -> Path:
        return self.data_dir / "scantrad.sqlite3"

    @property
    def originals_dir(self) -> Path:
        return self.data_dir / "originals"

    @property
    def results_dir(self) -> Path:
        return self.data_dir / "results"

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        """Crée les répertoires de données s'ils n'existent pas."""
        for d in (self.data_dir, self.originals_dir, self.results_dir, self.tmp_dir):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance unique de configuration (mise en cache)."""
    return Settings()
