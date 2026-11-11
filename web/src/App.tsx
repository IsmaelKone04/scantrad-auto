/** Coquille de l'application : en-tête + routage. */

import { Route, Routes } from "react-router-dom";
import { HomePage } from "./pages/HomePage";
import { ChapterPage } from "./pages/ChapterPage";

export function App() {
  return (
    <div className="min-h-screen bg-slate-900 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-4xl items-center gap-3 px-4 py-4">
          <svg
            width="32"
            height="32"
            viewBox="0 0 32 32"
            aria-hidden
            className="shrink-0"
          >
            <rect x="2" y="4" width="28" height="22" rx="6" fill="#6366f1" />
            <path d="M10 26l-2 4 7-4z" fill="#6366f1" />
            <text x="16" y="19" textAnchor="middle" fontSize="11" fill="white" fontFamily="sans-serif">
              译→FR
            </text>
          </svg>
          <div>
            <h1 className="text-lg font-bold">Scantrad Auto</h1>
            <p className="text-xs text-slate-400">
              Traduction automatisée de manhua &amp; manhwa — 100 % locale et open source
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-4 py-8">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/chapters/:id" element={<ChapterPage />} />
        </Routes>
      </main>

      <footer className="mx-auto max-w-4xl px-4 pb-6 text-center text-xs text-slate-600">
        Scantrad Auto — usage personnel uniquement. Respectez les droits des auteurs.
      </footer>
    </div>
  );
}
