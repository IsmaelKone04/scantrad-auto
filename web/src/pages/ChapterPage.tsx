/**
 * Page d'un chapitre : lancement d'une traduction, suivi de progression,
 * historique des jobs, lecteur (traduit + VO) et téléchargement.
 */

import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  chapterPageUrl,
  createJob,
  downloadUrl,
  getChapter,
  getJobPageCount,
  jobPageUrl,
} from "../api/client";
import type { ChapterDetail, Job } from "../api/types";
import { LanguageSelector } from "../components/LanguageSelector";
import type { TranslationChoice } from "../components/LanguageSelector";
import { ProgressBar } from "../components/ProgressBar";
import { Reader } from "../components/Reader";
import { useJobPolling } from "../hooks/useJobPolling";
import { formatBytes, formatDate } from "../utils/format";

export function ChapterPage() {
  const { id } = useParams<{ id: string }>();
  const [chapter, setChapter] = useState<ChapterDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [launching, setLaunching] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [readerJob, setReaderJob] = useState<Job | null>(null);
  const [readerPageCount, setReaderPageCount] = useState<number>(0);

  const { job: polledJob, error: pollError } = useJobPolling(activeJobId);

  const reload = useCallback(() => {
    if (!id) return;
    getChapter(id)
      .then((data) => {
        setChapter(data);
        setLoadError(null);
        // Reprend automatiquement le suivi d'un job encore actif
        const running = data.jobs.find(
          (j) => j.status === "running" || j.status === "pending",
        );
        if (running) setActiveJobId(running.id);
      })
      .catch((err: unknown) =>
        setLoadError(err instanceof Error ? err.message : "Chapitre introuvable."),
      );
  }, [id]);

  useEffect(() => {
    reload();
  }, [reload]);

  // À la fin du job suivi : recharge l'historique
  useEffect(() => {
    if (polledJob && (polledJob.status === "done" || polledJob.status === "error")) {
      reload();
    }
  }, [polledJob?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  const launch = async (choice: TranslationChoice): Promise<void> => {
    if (!chapter) return;
    setLaunching(true);
    try {
      const job = await createJob({
        chapter_id: chapter.id,
        source_lang: choice.pair.source_lang,
        target_lang: choice.pair.target_lang,
        translation_engine: choice.engine,
        output_format: choice.outputFormat,
      });
      setActiveJobId(job.id);
      reload();
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Échec du lancement.");
    } finally {
      setLaunching(false);
    }
  };

  const openReader = async (job: Job): Promise<void> => {
    try {
      const { count } = await getJobPageCount(job.id);
      setReaderJob(job);
      setReaderPageCount(count);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Lecture impossible.");
    }
  };

  if (loadError) {
    return (
      <div className="space-y-4">
        <p role="alert" className="rounded-lg bg-red-950/60 px-4 py-3 text-sm text-red-300">
          {loadError}
        </p>
        <Link to="/" className="text-sm text-indigo-300 hover:underline">
          ← Retour à l'accueil
        </Link>
      </div>
    );
  }
  if (!chapter) {
    return <p className="text-sm text-slate-400">Chargement…</p>;
  }

  const displayedJob =
    polledJob ?? chapter.jobs.find((j) => j.id === activeJobId) ?? null;

  return (
    <div className="space-y-8">
      <div>
        <Link to="/" className="text-sm text-indigo-300 hover:underline">
          ← Tous les chapitres
        </Link>
        <h2 className="mt-1 text-xl font-semibold text-slate-100">
          {chapter.original_filename}
        </h2>
        <p className="text-xs text-slate-400">
          {chapter.page_count ?? "?"} pages · {chapter.file_format.toUpperCase()} · importé le{" "}
          {formatDate(chapter.uploaded_at)}
        </p>
      </div>

      <section className="rounded-xl border border-slate-700 bg-slate-800/60 p-4">
        <h3 className="mb-3 text-sm font-semibold text-slate-200">Nouvelle traduction</h3>
        <LanguageSelector onLaunch={(choice) => void launch(choice)} busy={launching} />
      </section>

      {displayedJob && (
        <section className="rounded-xl border border-slate-700 bg-slate-800/60 p-4">
          <h3 className="mb-3 text-sm font-semibold text-slate-200">
            Traduction {displayedJob.source_lang} → {displayedJob.target_lang}
          </h3>
          <ProgressBar job={displayedJob} />
          {pollError && <p className="mt-2 text-xs text-amber-400">{pollError}</p>}
        </section>
      )}

      <section>
        <h3 className="mb-3 text-sm font-semibold text-slate-200">Historique</h3>
        {chapter.jobs.length === 0 ? (
          <p className="text-sm text-slate-400">Aucune traduction lancée pour ce chapitre.</p>
        ) : (
          <ul className="space-y-2">
            {chapter.jobs.map((job) => (
              <li
                key={job.id}
                className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-700 bg-slate-800/40 px-4 py-3 text-sm"
              >
                <span
                  className={`inline-block h-2.5 w-2.5 rounded-full ${
                    job.status === "done"
                      ? "bg-emerald-400"
                      : job.status === "error"
                        ? "bg-red-400"
                        : "animate-pulse bg-indigo-400"
                  }`}
                  aria-hidden
                />
                <span className="text-slate-200">
                  {job.source_lang} → {job.target_lang}
                </span>
                <span className="text-xs text-slate-500">
                  {job.translation_engine} · {job.output_format.toUpperCase()} ·{" "}
                  {formatDate(job.created_at)}
                  {job.result_size_bytes !== null && ` · ${formatBytes(job.result_size_bytes)}`}
                </span>
                <span className="ml-auto flex gap-2">
                  {(job.status === "pending" || job.status === "running") && (
                    <button
                      type="button"
                      onClick={() => setActiveJobId(job.id)}
                      className="rounded-lg border border-slate-600 px-3 py-1 text-xs text-slate-300 hover:border-indigo-400"
                    >
                      Suivre
                    </button>
                  )}
                  {job.status === "done" && (
                    <>
                      <button
                        type="button"
                        onClick={() => void openReader(job)}
                        className="rounded-lg border border-slate-600 px-3 py-1 text-xs text-slate-300 hover:border-indigo-400"
                      >
                        📖 Lire
                      </button>
                      <a
                        href={downloadUrl(job.id)}
                        className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-medium text-white hover:bg-indigo-500"
                      >
                        ⬇ Télécharger
                      </a>
                    </>
                  )}
                  {job.status === "error" && (
                    <span className="max-w-xs truncate text-xs text-red-400" title={job.error_message ?? ""}>
                      {job.error_message}
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {readerJob && readerPageCount > 0 && (
        <section>
          <h3 className="mb-3 text-sm font-semibold text-slate-200">
            Lecture — {readerJob.source_lang} → {readerJob.target_lang}
          </h3>
          <Reader
            pageCount={readerPageCount}
            pageUrl={(index) => jobPageUrl(readerJob.id, index)}
            altPageUrl={(index) => chapterPageUrl(chapter.id, index)}
            altLabel="Voir la VO"
          />
        </section>
      )}
    </div>
  );
}
