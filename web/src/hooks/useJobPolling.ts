/**
 * Hook de suivi d'un job : interroge `GET /api/jobs/{id}` toutes les 2 s
 * et s'arrête automatiquement quand le job est terminé (ou en erreur).
 */

import { useEffect, useRef, useState } from "react";
import { getJob } from "../api/client";
import type { Job } from "../api/types";

const POLL_INTERVAL_MS = 2000;

interface JobPollingState {
  job: Job | null;
  error: string | null;
}

export function useJobPolling(jobId: string | null): JobPollingState {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stoppedRef = useRef(false);

  useEffect(() => {
    if (!jobId) {
      setJob(null);
      setError(null);
      return;
    }
    stoppedRef.current = false;
    let timer: ReturnType<typeof setInterval> | null = null;

    const poll = async (): Promise<void> => {
      try {
        const current = await getJob(jobId);
        if (stoppedRef.current) return;
        setJob(current);
        setError(null);
        if (current.status === "done" || current.status === "error") {
          if (timer !== null) clearInterval(timer);
          timer = null;
        }
      } catch (err) {
        if (stoppedRef.current) return;
        setError(err instanceof Error ? err.message : "Erreur inconnue");
      }
    };

    void poll(); // premier appel immédiat
    timer = setInterval(() => void poll(), POLL_INTERVAL_MS);

    return () => {
      stoppedRef.current = true;
      if (timer !== null) clearInterval(timer);
    };
  }, [jobId]);

  return { job, error };
}
