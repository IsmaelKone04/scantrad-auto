/** Hook de chargement de la liste des chapitres, avec rafraîchissement manuel. */

import { useCallback, useEffect, useState } from "react";
import { listChapters } from "../api/client";
import type { Chapter } from "../api/types";

interface ChaptersState {
  chapters: Chapter[];
  loading: boolean;
  error: string | null;
  refresh: () => void;
}

export function useChapters(): ChaptersState {
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    setLoading(true);
    listChapters()
      .then((data) => {
        setChapters(data);
        setError(null);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Erreur inconnue");
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { chapters, loading, error, refresh };
}
