"""Manipulation des fichiers chapitres : CBZ/ZIP et PDF.

Sécurité (DevSecOps) :
- Protection « zip-slip » : on ne fait JAMAIS ``extractall`` avec les noms
  bruts de l'archive ; chaque entrée est lue en mémoire puis écrite sous un
  nom contrôlé par nous.
- Les noms de fichiers uploadés ne servent jamais de chemin disque
  (stockage sous UUID, nom original conservé en métadonnée seulement).

Licences : PDF géré par ``pypdfium2`` (BSD/Apache) et non PyMuPDF (AGPL),
afin de rester distribuable sous licence MIT.
"""

from __future__ import annotations

import io
import logging
import re
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
ALLOWED_UPLOAD_EXTENSIONS = {".cbz", ".zip", ".pdf"}


class ChapterFileError(Exception):
    """Fichier chapitre invalide ou illisible."""


def detect_format(filename: str) -> str:
    """Déduit le format ('cbz' | 'zip' | 'pdf') depuis l'extension du fichier."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ChapterFileError(
            f"Extension non supportée : {ext or '(aucune)'} — formats acceptés : .cbz, .zip, .pdf"
        )
    return ext.lstrip(".")


def natural_sort_key(name: str) -> list[object]:
    """Clé de tri « naturel » : page2 < page10 (contrairement au tri ASCII)."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


# ---------------------------------------------------------------------------
# Lecture des archives ZIP/CBZ
# ---------------------------------------------------------------------------

def _zip_image_names(archive: zipfile.ZipFile) -> list[str]:
    """Liste les entrées image d'une archive, triées en ordre de lecture."""
    names = [
        info.filename
        for info in archive.infolist()
        if not info.is_dir()
        and Path(info.filename).suffix.lower() in IMAGE_EXTENSIONS
        # Ignore les fichiers cachés/systèmes (__MACOSX, .DS_Store…)
        and not Path(info.filename).name.startswith((".", "_"))
    ]
    names.sort(key=natural_sort_key)
    return names


# ---------------------------------------------------------------------------
# API publique
# ---------------------------------------------------------------------------

def count_pages(path: Path, fmt: str) -> int:
    """Compte les pages d'un chapitre. Lève ChapterFileError si illisible."""
    try:
        if fmt in ("cbz", "zip"):
            with zipfile.ZipFile(path) as z:
                return len(_zip_image_names(z))
        if fmt == "pdf":
            import pypdfium2 as pdfium

            pdf = pdfium.PdfDocument(str(path))
            try:
                return len(pdf)
            finally:
                pdf.close()
        raise ChapterFileError(f"Format inconnu : {fmt}")
    except ChapterFileError:
        raise
    except Exception as exc:  # zipfile.BadZipFile, erreurs pdfium…
        raise ChapterFileError(f"Fichier illisible ({fmt}) : {exc}") from exc


def extract_images(path: Path, fmt: str, dest_dir: Path, dpi: int = 200) -> list[Path]:
    """Extrait toutes les pages d'un chapitre en images dans ``dest_dir``.

    Args:
        path: fichier source (.cbz/.zip/.pdf).
        fmt: format détecté ('cbz' | 'zip' | 'pdf').
        dest_dir: dossier de destination (créé si absent).
        dpi: résolution de rendu pour les PDF.

    Returns:
        Liste ordonnée des chemins d'images extraites (001.png, 002.png…).
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    pages: list[Path] = []

    if fmt in ("cbz", "zip"):
        with zipfile.ZipFile(path) as z:
            names = _zip_image_names(z)
            if not names:
                raise ChapterFileError("Archive sans aucune image.")
            for idx, name in enumerate(names, start=1):
                # Anti zip-slip : nom de sortie contrôlé par nous, jamais celui de l'archive
                ext = Path(name).suffix.lower()
                out = dest_dir / f"{idx:04d}{ext}"
                out.write_bytes(z.read(name))
                pages.append(out)
    elif fmt == "pdf":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(str(path))
        try:
            if len(pdf) == 0:
                raise ChapterFileError("PDF sans aucune page.")
            scale = dpi / 72  # pdfium travaille en points (1 pt = 1/72 pouce)
            for idx in range(len(pdf)):
                bitmap = pdf[idx].render(scale=scale)
                pil_image = bitmap.to_pil()
                out = dest_dir / f"{idx + 1:04d}.png"
                pil_image.save(out, format="PNG")
                pages.append(out)
        finally:
            pdf.close()
    else:
        raise ChapterFileError(f"Format inconnu : {fmt}")

    logger.info("Extraction de %s : %d page(s) vers %s", path.name, len(pages), dest_dir)
    return pages


def read_page(path: Path, fmt: str, index: int, dpi: int = 150) -> tuple[bytes, str]:
    """Lit UNE page d'un chapitre sans tout extraire (pour le lecteur web).

    Args:
        path: fichier chapitre.
        fmt: 'cbz' | 'zip' | 'pdf'.
        index: numéro de page, base 0.
        dpi: résolution de rendu (PDF uniquement).

    Returns:
        (octets de l'image, type MIME).
    """
    if fmt in ("cbz", "zip"):
        with zipfile.ZipFile(path) as z:
            names = _zip_image_names(z)
            if not 0 <= index < len(names):
                raise ChapterFileError(f"Page {index} hors limites (0..{len(names) - 1})")
            name = names[index]
            mime = {
                ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                ".webp": "image/webp", ".bmp": "image/bmp",
            }[Path(name).suffix.lower()]
            return z.read(name), mime

    if fmt == "pdf":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(str(path))
        try:
            if not 0 <= index < len(pdf):
                raise ChapterFileError(f"Page {index} hors limites (0..{len(pdf) - 1})")
            bitmap = pdf[index].render(scale=dpi / 72)
            pil_image = bitmap.to_pil().convert("RGB")
            buffer = io.BytesIO()
            pil_image.save(buffer, format="JPEG", quality=85)
            return buffer.getvalue(), "image/jpeg"
        finally:
            pdf.close()

    raise ChapterFileError(f"Format inconnu : {fmt}")
