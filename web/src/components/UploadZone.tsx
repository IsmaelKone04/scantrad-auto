/**
 * Zone de dépôt (drag & drop) pour les fichiers .cbz / .zip / .pdf,
 * avec validation côté client et barre de progression d'upload.
 */

import { useCallback, useRef, useState } from "react";
import type { DragEvent, ChangeEvent } from "react";
import { uploadChapter } from "../api/client";
import type { Chapter } from "../api/types";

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
      } catch (err) {
        setError(err instanceof Error ? err.message : "Échec de l'upload.");
      } finally {
        setProgress(null);
        setFileName(null);
      }
    },
    [onUploadComplete],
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
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
          dragActive
            ? "border-indigo-400 bg-indigo-950/40"
            : "border-slate-600 bg-slate-800/40 hover:border-indigo-500"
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
            <p className="text-sm text-slate-300">
              Envoi de <span className="font-semibold text-white">{fileName}</span>…
            </p>
            <div className="mx-auto h-2 w-64 overflow-hidden rounded-full bg-slate-700">
              <div
                className="h-full bg-indigo-500 transition-all"
                style={{ width: `${progress ?? 0}%` }}
              />
            </div>
            <p className="text-xs text-slate-400">{progress ?? 0} %</p>
          </div>
        ) : (
          <>
            <p className="text-3xl">📥</p>
            <p className="mt-2 font-medium text-slate-200">
              Glissez un chapitre ici, ou cliquez pour parcourir
            </p>
            <p className="mt-1 text-sm text-slate-400">
              CBZ, ZIP ou PDF — {MAX_SIZE_MB} Mo max
            </p>
          </>
        )}
      </div>
      {error && (
        <p role="alert" className="mt-3 rounded-lg bg-red-950/60 px-4 py-2 text-sm text-red-300">
          {error}
        </p>
      )}
    </div>
  );
}
