/**
 * Lecteur de chapitre : défilement vertical (style manga/webtoon),
 * chargement paresseux des images, navigation clavier, plein écran,
 * et bascule VO / version traduite.
 */

import { useCallback, useEffect, useRef, useState } from "react";

interface ReaderProps {
  /** Nombre total de pages. */
  pageCount: number;
  /** Construit l'URL de la page n (base 0). */
  pageUrl: (index: number) => string;
  /** URL alternative (version originale) — active la bascule VO si fournie. */
  altPageUrl?: (index: number) => string;
  altLabel?: string;
}

function LazyPage({ src, index }: { src: string; index: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: "600px" }, // précharge 600px avant d'arriver sur la page
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={ref} className="flex min-h-40 w-full items-center justify-center">
      {visible ? (
        failed ? (
          <p className="py-10 text-sm text-red-400">Page {index + 1} indisponible</p>
        ) : (
          <img
            src={src}
            alt={`Page ${index + 1}`}
            loading="lazy"
            onError={() => setFailed(true)}
            className="w-full max-w-3xl select-none"
          />
        )
      ) : (
        <p className="py-10 text-xs text-slate-600">Page {index + 1}…</p>
      )}
    </div>
  );
}

export function Reader({ pageCount, pageUrl, altPageUrl, altLabel }: ReaderProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [showAlt, setShowAlt] = useState(false);

  const activeUrl = showAlt && altPageUrl ? altPageUrl : pageUrl;

  // Navigation clavier : flèches = défilement d'un écran
  const onKeyDown = useCallback((event: KeyboardEvent) => {
    const node = containerRef.current;
    if (!node) return;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      node.scrollBy({ top: node.clientHeight * 0.9, behavior: "smooth" });
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      node.scrollBy({ top: -node.clientHeight * 0.9, behavior: "smooth" });
    }
  }, []);

  useEffect(() => {
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onKeyDown]);

  const toggleFullscreen = useCallback(() => {
    const node = containerRef.current;
    if (!node) return;
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else {
      void node.requestFullscreen().catch(() => {
        /* plein écran refusé par le navigateur : non bloquant */
      });
    }
  }, []);

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-400">
          {pageCount} page{pageCount > 1 ? "s" : ""} — molette ou flèches pour naviguer
        </p>
        <div className="flex gap-2">
          {altPageUrl && (
            <button
              type="button"
              onClick={() => setShowAlt((v) => !v)}
              className="rounded-lg border border-slate-600 px-3 py-1 text-xs text-slate-300 hover:border-indigo-400"
            >
              {showAlt ? "Voir la traduction" : (altLabel ?? "Voir la VO")}
            </button>
          )}
          <button
            type="button"
            onClick={toggleFullscreen}
            className="rounded-lg border border-slate-600 px-3 py-1 text-xs text-slate-300 hover:border-indigo-400"
          >
            ⛶ Plein écran
          </button>
        </div>
      </div>

      <div
        ref={containerRef}
        className="max-h-[80vh] overflow-y-auto rounded-xl bg-black/40 p-2"
      >
        {Array.from({ length: pageCount }, (_, index) => (
          <LazyPage
            key={`${showAlt ? "alt" : "main"}-${index}`}
            src={activeUrl(index)}
            index={index}
          />
        ))}
      </div>
    </div>
  );
}
