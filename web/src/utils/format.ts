/** Petits utilitaires d'affichage (testés unitairement). */

/** 1536 -> "1,5 Ko", 1048576 -> "1,0 Mo"… */
export function formatBytes(bytes: number | null): string {
  if (bytes === null || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} o`;
  const units = ["Ko", "Mo", "Go"];
  let value = bytes;
  let unit = "o";
  for (const next of units) {
    if (value < 1024) break;
    value /= 1024;
    unit = next;
  }
  return `${value.toFixed(1).replace(".", ",")} ${unit}`;
}

/** Date ISO -> "10/11/2026 14:32" (locale fr). */
export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Libellés français des étapes du pipeline. */
export const STEP_LABELS: Record<string, string> = {
  pending: "En attente",
  extract: "Extraction des pages",
  detect_ocr: "Détection des bulles + OCR",
  translate: "Traduction",
  render: "Nettoyage & rendu du texte",
  assemble: "Assemblage",
  done: "Terminé",
  error: "Erreur",
};

export function stepLabel(step: string): string {
  return STEP_LABELS[step] ?? step;
}
