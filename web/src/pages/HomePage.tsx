/** Page d'accueil : upload + liste des chapitres. */

import { Link } from "react-router-dom";
import { UploadZone } from "../components/UploadZone";
import { useChapters } from "../hooks/useChapters";
import { deleteChapter } from "../api/client";
import { formatDate } from "../utils/format";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { SkeletonBlock } from "../components/ui/Skeleton";
import { useToast } from "../components/ui/Toast";

export function HomePage() {
  const { chapters, loading, error, refresh } = useChapters();
  const toast = useToast();

  const handleDelete = async (id: string, name: string): Promise<void> => {
    if (!window.confirm("Supprimer ce chapitre et toutes ses traductions ?")) return;
    try {
      await deleteChapter(id);
      refresh();
      toast.success(`"${name}" supprimé.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Échec de la suppression.");
    }
  };

  return (
    <div className="space-y-10">
      <UploadZone onUploadComplete={refresh} />

      <section>
        <h2 className="mb-4 text-lg font-semibold tracking-tight text-[var(--color-text)]">
          Mes chapitres
        </h2>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-500/20 bg-red-950/30 px-4 py-2 text-sm text-[var(--color-danger)]"
          >
            {error}
          </p>
        )}

        {loading && (
          <div className="space-y-3">
            <SkeletonBlock />
            <SkeletonBlock />
          </div>
        )}

        {!loading && !error && chapters.length === 0 && (
          <Card className="px-4 py-10 text-center text-sm text-[var(--color-text-faint)]">
            Aucun chapitre pour l'instant — déposez un CBZ ou un PDF ci-dessus. 👆
          </Card>
        )}

        <ul className="space-y-3">
          {chapters.map((chapter) => (
            <li key={chapter.id}>
              <Card className="flex items-center gap-4 px-5 py-4">
                <span className="text-2xl" aria-hidden>
                  {chapter.file_format === "pdf" ? "📄" : "📚"}
                </span>
                <div className="min-w-0 flex-1">
                  <Link
                    to={`/chapters/${chapter.id}`}
                    className="block truncate font-medium tracking-tight text-[var(--color-text)] transition-colors hover:text-[var(--color-accent)]"
                  >
                    {chapter.original_filename}
                  </Link>
                  <p className="text-xs text-[var(--color-text-faint)]">
                    {chapter.page_count ?? "?"} pages · {chapter.file_format.toUpperCase()} ·{" "}
                    {formatDate(chapter.uploaded_at)}
                  </p>
                </div>
                <Link to={`/chapters/${chapter.id}`} className="btn-primary text-sm">
                  Ouvrir
                </Link>
                <Button
                  variant="secondary"
                  aria-label={`Supprimer ${chapter.original_filename}`}
                  onClick={() => void handleDelete(chapter.id, chapter.original_filename)}
                  className="hover:border-red-400/60 hover:text-red-300"
                >
                  🗑
                </Button>
              </Card>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
