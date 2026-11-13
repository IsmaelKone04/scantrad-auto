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
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { SkeletonBlock } from "../components/ui/Skeleton";
import { useToast } from "../components/ui/Toast";

export function ChapterPage() {
  const { id } = useParams<{ id: string }>();
  const [chapter, setChapter] = useState<ChapterDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [launching, setLaunching] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [readerJob, setReaderJob] = useState<Job | null>(null);
  const [readerPageCount, setReaderPageCount] = useState<number>(0);
  const toast = useToast();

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
      toast.info("Traduction lancée.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Échec du lancement.");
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
      toast.error(err instanceof Error ? err.message : "Lecture impossible.");
    }
  };

  if (loadError) {
    return (
      <div className="space-y-4">
        <p
          role="alert"
          className="rounded-xl border border-red-500/20 bg-red-950/30 px-4 py-3 text-sm text-[var(--color-danger)]"
        >
          {loadError}
        </p>
        <Link to="/" className="text-sm text-[var(--color-accent)] hover:underline">
          ← Retour à l'accueil
        </Link>
      </div>
    );
  }
  if (!chapter) {
    return (
      <div className="space-y-4">
        <SkeletonBlock />
        <SkeletonBlock />
      </div>
    );
  }

  const displayedJob =
    polledJob ?? chapter.jobs.find((j) => j.id === activeJobId) ?? null;

  return (
    <div className="space-y-8">
      <div>
        <Link to="/" className="text-sm text-[var(--color-accent)] hover:underline">
          ← Tous les chapitres
        </Link>
        <h2 className="mt-1 text-xl font-semibold tracking-tight text-[var(--color-text)]">
          {chapter.original_filename}
        </h2>
        <p className="text-xs text-[var(--color-text-faint)]">
          {chapter.page_count ?? "?"} pages · {chapter.file_format.toUpperCase()} · importé le{" "}
          {formatDate(chapter.uploaded_at)}
        </p>
      </div>

      <Card className="p-5">
        <h3 className="mb-4 text-sm font-semibold tracking-tight text-[var(--color-text)]">
          Nouvelle traduction
        </h3>
        <LanguageSelector onLaunch={(choice) => void launch(choice)} busy={launching} />
      </Card>

      {displayedJob && (
        <Card className="p-5">
          <h3 className="mb-4 text-sm font-semibold tracking-tight text-[var(--color-text)]">
            Traduction {displayedJob.source_lang} → {displayedJob.target_lang}
          </h3>
          <ProgressBar job={displayedJob} />
          {pollError && <p className="mt-2 text-xs text-amber-400">{pollError}</p>}
        </Card>
      )}

      <section>
        <h3 className="mb-4 text-sm font-semibold tracking-tight text-[var(--color-text)]">
          Historique
        </h3>
        {chapter.jobs.length === 0 ? (
          <p className="text-sm text-[var(--color-text-faint)]">
            Aucune traduction lancée pour ce chapitre.
          </p>
        ) : (
          <ul className="space-y-3">
            {chapter.jobs.map((job) => (
              <li key={job.id}>
                <Card className="flex flex-wrap items-center gap-3 px-5 py-4 text-sm">
                  <span
                    className={`inline-block h-2.5 w-2.5 rounded-full ${
                      job.status === "done"
                        ? "bg-[var(--color-success)]"
                        : job.status === "error"
                          ? "bg-[var(--color-danger)]"
                          : "animate-pulse bg-[var(--color-accent)]"
                    }`}
                    aria-hidden
                  />
                  <span className="text-[var(--color-text)]">
                    {job.source_lang} → {job.target_lang}
                  </span>
                  <span className="text-xs text-[var(--color-text-faint)]">
                    {job.translation_engine} · {job.output_format.toUpperCase()} ·{" "}
                    {formatDate(job.created_at)}
                    {job.result_size_bytes !== null && ` · ${formatBytes(job.result_size_bytes)}`}
                  </span>
                  <span className="ml-auto flex gap-2">
                    {(job.status === "pending" || job.status === "running") && (
                      <Button variant="secondary" onClick={() => setActiveJobId(job.id)}>
                        Suivre
                      </Button>
                    )}
                    {job.status === "done" && (
                      <>
                        <Button variant="secondary" onClick={() => void openReader(job)}>
                          📖 Lire
                        </Button>
                        <a href={downloadUrl(job.id)} className="btn-primary text-xs">
                          ⬇ Télécharger
                        </a>
                      </>
                    )}
                    {job.status === "error" && (
                      <span
                        className="max-w-xs truncate text-xs text-[var(--color-danger)]"
                        title={job.error_message ?? ""}
                      >
                        {job.error_message}
                      </span>
                    )}
                  </span>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </section>

      {readerJob && readerPageCount > 0 && (
        <section>
          <h3 className="mb-4 text-sm font-semibold tracking-tight text-[var(--color-text)]">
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
