/**
 * Barre de progression d'un job, avec les étapes du pipeline.
 * L'étape active est surlignée ; l'erreur éventuelle est affichée.
 */

import type { Job } from "../api/types";
import { stepLabel } from "../utils/format";

const PIPELINE_STEPS = ["extract", "detect_ocr", "translate", "render", "assemble"] as const;

interface ProgressBarProps {
  job: Job;
}

export function ProgressBar({ job }: ProgressBarProps) {
  const isError = job.status === "error";
  const isDone = job.status === "done";

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between text-xs text-[var(--color-text-faint)]">
        <span>
          {isError
            ? "Échec de la traduction"
            : isDone
              ? "Traduction terminée"
              : stepLabel(job.current_step)}
        </span>
        <span className="text-gradient text-sm font-semibold">{job.progress_pct} %</span>
      </div>

      <div className="h-2 overflow-hidden rounded-full bg-[var(--color-surface-2)]">
        <div
          className={`h-full rounded-full transition-all duration-700 ${
            isError
              ? "bg-[var(--color-danger)]"
              : isDone
                ? "bg-[var(--color-success)]"
                : "animate-pulse bg-gradient-to-r from-[var(--color-accent)] to-[var(--color-accent-2)]"
          }`}
          style={{ width: `${Math.max(job.progress_pct, 2)}%` }}
        />
      </div>

      <ol className="flex flex-wrap gap-x-4 gap-y-1 text-[11px]">
        {PIPELINE_STEPS.map((step) => {
          const stepIndex = PIPELINE_STEPS.indexOf(step);
          const currentIndex = PIPELINE_STEPS.indexOf(
            job.current_step as (typeof PIPELINE_STEPS)[number],
          );
          const isActive = step === job.current_step && !isDone && !isError;
          const isPast = isDone || (currentIndex >= 0 && stepIndex < currentIndex);
          return (
            <li
              key={step}
              className={`transition-colors duration-200 ${
                isActive
                  ? "font-semibold text-[var(--color-accent)]"
                  : isPast
                    ? "text-[var(--color-success)]"
                    : "text-[var(--color-text-faint)]"
              }`}
            >
              {isPast ? "✓ " : ""}
              {stepLabel(step)}
            </li>
          );
        })}
      </ol>

      {isError && job.error_message && (
        <p
          role="alert"
          className="rounded-xl border border-red-500/20 bg-red-950/30 px-3 py-2 text-xs text-[var(--color-danger)]"
        >
          {job.error_message}
        </p>
      )}
    </div>
  );
}
