/**
 * Zone de dépôt (drag & drop) pour les fichiers .cbz / .zip / .pdf,
 * avec validation côté client et barre de progression d'upload.
 */

import { useCallback, useRef, useState } from "react";
import type { DragEvent, ChangeEvent } from "react";
import { uploadChapter } from "../api/client";
import type { Chapter } from "../api/types";
import { useToast } from "./ui/Toast";

const ALLOWED_EXTENSIONS = [".cbz", ".zip", ".pdf"];
const MAX_SIZE_MB = 500;

interface UploadZoneProps {
  onUploadComplete: (chapter: Chapter) => void;
}

export function UploadZone({ onUploadComplete }: UploadZoneProps) {
  const [dragActive, setDragActive] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const toast = useToast();

  const handleFile = useCallback(
    async (file: File) => {
      setError(null);
      const extension = `.${file.name.split(".").pop()?.toLowerCase() ?? ""}`;
      if (!ALLOWED_EXTENSIONS.includes(extension)) {
        setError(`Format non supporté (${extension}). Formats acceptés : CBZ, ZIP, PDF.`);
        return;
      }
      if (file.size > MAX_SIZE_MB * 1024 * 1024) {
        setError(`Fichier trop volumineux (max ${MAX_SIZE_MB} Mo).`);
        return;
      }
      setFileName(file.name);
      setProgress(0);
      try {
        const chapter = await uploadChapter(file, setProgress);
        onUploadComplete(chapter);
        toast.success(`"${chapter.original_filename}" importé avec succès.`);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Échec de l'upload.";
        setError(message);
        toast.error(message);
      } finally {
        setProgress(null);
        setFileName(null);
      }
    },
    [onUploadComplete, toast],
  );

  const onDrop = useCallback(
    (event: DragEvent<HTMLDivElement>) => {
      event.preventDefault();
      setDragActive(false);
      const file = event.dataTransfer.files[0];
      if (file) void handleFile(file);
    },
    [handleFile],
  );

  const onInputChange = useCallback(
    (event: ChangeEvent<HTMLInputElement>) => {
      const file = event.target.files?.[0];
      if (file) void handleFile(file);
      event.target.value = ""; // permet de re-sélectionner le même fichier
    },
    [handleFile],
  );

  const uploading = progress !== null;

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        aria-label="Déposer un fichier CBZ, ZIP ou PDF"
        onClick={() => !uploading && inputRef.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !uploading) inputRef.current?.click();
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-12 text-center backdrop-blur-xl transition-all duration-200 ${
          dragActive
            ? "border-[var(--color-accent)] bg-[var(--color-accent-soft)] scale-[1.01]"
            : "border-[var(--color-border-strong)] bg-[color-mix(in_srgb,var(--color-surface)_55%,transparent)] hover:border-[var(--color-accent)]"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".cbz,.zip,.pdf"
          className="hidden"
          onChange={onInputChange}
        />
        {uploading ? (
          <div className="space-y-3">
            <p className="text-sm text-[var(--color-text-muted)]">
              Envoi de <span className="font-semibold text-[var(--color-text)]">{fileName}</span>…
            </p>
            <div className="mx-auto h-2 w-64 overflow-hidden rounded-full bg-[var(--color-surface-2)]">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[var(--color-accent)] to-[var(--color-accent-2)] transition-all"
                style={{ width: `${progress ?? 0}%` }}
              />
            </div>
            <p className="text-xs text-[var(--color-text-faint)]">{progress ?? 0} %</p>
          </div>
        ) : (
          <>
            <p className="text-3xl">📥</p>
            <p className="mt-3 font-medium tracking-tight text-[var(--color-text)]">
              Glissez un chapitre ici, ou cliquez pour parcourir
            </p>
            <p className="mt-1 text-sm text-[var(--color-text-faint)]">
              CBZ, ZIP ou PDF — {MAX_SIZE_MB} Mo max
            </p>
          </>
        )}
      </div>
      {error && (
        <p
          role="alert"
          className="mt-3 rounded-xl border border-red-500/20 bg-red-950/30 px-4 py-2 text-sm text-[var(--color-danger)]"
        >
          {error}
        </p>
      )}
    </div>
  );
}
