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
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-slate-400">
        <span>
          {isError
            ? "Échec de la traduction"
            : isDone
              ? "Traduction terminée"
              : stepLabel(job.current_step)}
        </span>
        <span>{job.progress_pct} %</span>
      </div>

      <div className="h-2.5 overflow-hidden rounded-full bg-slate-700">
        <div
          className={`h-full transition-all duration-700 ${
            isError ? "bg-red-500" : isDone ? "bg-emerald-500" : "animate-pulse bg-indigo-500"
          }`}
          style={{ width: `${Math.max(job.progress_pct, 2)}%` }}
        />
      </div>

      <ol className="flex flex-wrap gap-x-3 gap-y-1 text-[11px]">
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
              className={
                isActive
                  ? "font-semibold text-indigo-300"
                  : isPast
                    ? "text-emerald-400"
                    : "text-slate-500"
              }
            >
              {isPast ? "✓ " : ""}
              {stepLabel(step)}
            </li>
          );
        })}
      </ol>

      {isError && job.error_message && (
        <p role="alert" className="rounded-lg bg-red-950/60 px-3 py-2 text-xs text-red-300">
          {job.error_message}
        </p>
      )}
    </div>
  );
}
