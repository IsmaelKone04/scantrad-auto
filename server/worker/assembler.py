"""Étape 6 — Assemblage des pages traduites en fichier final (CBZ ou PDF).

PDF : généré avec Pillow (``save_all``) et non PyMuPDF — même rendu,
licence permissive (PyMuPDF est AGPL, incompatible avec notre licence MIT).
"""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

JPEG_QUALITY = 95


class Assembler:
    """Assemble une liste d'images (pages) en un fichier CBZ ou PDF."""

    @staticmethod
    def assemble(images: list[np.ndarray], output_path: Path, fmt: str = "cbz") -> Path:
        """Crée le fichier final.

        Args:
            images: pages en BGR, dans l'ordre de lecture.
            output_path: chemin du fichier à créer (extension incluse).
            fmt: 'cbz' ou 'pdf'.

        Returns:
            Le chemin du fichier créé.
        """
        if not images:
            raise ValueError("Aucune page à assembler.")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        pil_pages = [Image.fromarray(img[:, :, ::-1]).convert("RGB") for img in images]  # BGR->RGB

        if fmt == "cbz":
            # Un CBZ est un simple ZIP d'images, nommées en ordre de lecture.
            with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for index, page in enumerate(pil_pages, start=1):
                    import io

                    buffer = io.BytesIO()
                    page.save(buffer, format="JPEG", quality=JPEG_QUALITY)
                    archive.writestr(f"{index:03d}.jpg", buffer.getvalue())
        elif fmt == "pdf":
            # Pillow sait écrire un PDF multi-pages directement.
            pil_pages[0].save(
                output_path,
                format="PDF",
                save_all=True,
                append_images=pil_pages[1:],
                quality=JPEG_QUALITY,
            )
        else:
            raise ValueError(f"Format de sortie inconnu : {fmt}")

        size = output_path.stat().st_size
        logger.info("Fichier assemblé : %s (%d pages, %d octets)", output_path.name, len(images), size)
        return output_path
