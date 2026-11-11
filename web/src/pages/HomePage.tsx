/** Page d'accueil : upload + liste des chapitres. */

import { Link } from "react-router-dom";
import { UploadZone } from "../components/UploadZone";
import { useChapters } from "../hooks/useChapters";
import { deleteChapter } from "../api/client";
import { formatDate } from "../utils/format";

export function HomePage() {
  const { chapters, loading, error, refresh } = useChapters();

  const handleDelete = async (id: string): Promise<void> => {
    if (!window.confirm("Supprimer ce chapitre et toutes ses traductions ?")) return;
    try {
      await deleteChapter(id);
      refresh();
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Échec de la suppression.");
    }
  };

  return (
    <div className="space-y-8">
      <UploadZone onUploadComplete={refresh} />

      <section>
        <h2 className="mb-3 text-lg font-semibold text-slate-100">Mes chapitres</h2>

        {error && (
          <p role="alert" className="rounded-lg bg-red-950/60 px-4 py-2 text-sm text-red-300">
            {error}
          </p>
        )}
        {loading && <p className="text-sm text-slate-400">Chargement…</p>}
        {!loading && !error && chapters.length === 0 && (
          <p className="rounded-xl border border-slate-700 bg-slate-800/40 px-4 py-6 text-center text-sm text-slate-400">
            Aucun chapitre pour l'instant — déposez un CBZ ou un PDF ci-dessus. 👆
          </p>
        )}

        <ul className="space-y-2">
          {chapters.map((chapter) => (
            <li
              key={chapter.id}
              className="flex items-center gap-4 rounded-xl border border-slate-700 bg-slate-800/60 px-4 py-3"
            >
              <span className="text-2xl" aria-hidden>
                {chapter.file_format === "pdf" ? "📄" : "📚"}
              </span>
              <div className="min-w-0 flex-1">
                <Link
                  to={`/chapters/${chapter.id}`}
                  className="block truncate font-medium text-slate-100 hover:text-indigo-300"
                >
                  {chapter.original_filename}
                </Link>
                <p className="text-xs text-slate-400">
                  {chapter.page_count ?? "?"} pages · {chapter.file_format.toUpperCase()} ·{" "}
                  {formatDate(chapter.uploaded_at)}
                </p>
              </div>
              <Link
                to={`/chapters/${chapter.id}`}
                className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-500"
              >
                Ouvrir
              </Link>
              <button
                type="button"
                onClick={() => void handleDelete(chapter.id)}
                aria-label={`Supprimer ${chapter.original_filename}`}
                className="rounded-lg border border-slate-600 px-3 py-1.5 text-sm text-slate-400 hover:border-red-400 hover:text-red-300"
              >
                🗑
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
