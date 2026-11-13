/** Coquille de l'application : en-tête + routage. */

import { Route, Routes } from "react-router-dom";
import { HomePage } from "./pages/HomePage";
import { ChapterPage } from "./pages/ChapterPage";
import { ToastProvider } from "./components/ui/Toast";
import { ThemeProvider, ThemeToggle } from "./components/ui/Theme";

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
      <div className="relative min-h-screen text-[var(--color-text)]">
        <div className="bg-mesh" />
        <div className="bg-grain" />

        <div className="relative z-10 flex min-h-screen flex-col">
          <header className="sticky top-0 z-20 border-b border-[var(--color-border)] bg-[color-mix(in_srgb,var(--color-bg)_75%,transparent)] backdrop-blur-xl">
            <div className="mx-auto flex max-w-4xl items-center gap-3 px-4 py-5">
              <svg width="34" height="34" viewBox="0 0 32 32" aria-hidden className="shrink-0">
                <defs>
                  <linearGradient id="logo-grad" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0" stopColor="#2563eb" />
                    <stop offset="1" stopColor="#3b82f6" />
                  </linearGradient>
                </defs>
                <rect x="2" y="4" width="28" height="22" rx="7" fill="url(#logo-grad)" />
                <path d="M10 26l-2 4 7-4z" fill="#3b82f6" />
                <text x="16" y="19" textAnchor="middle" fontSize="11" fill="white" fontFamily="sans-serif">
                  译→FR
                </text>
              </svg>
              <div className="flex-1">
                <h1 className="text-lg font-semibold tracking-tight text-[var(--color-text)]">
                  Scantrad <span className="text-gradient">Auto</span>
                </h1>
                <p className="text-xs text-[var(--color-text-faint)]">
                  Traduction automatisée de manhua &amp; manhwa — 100 % locale et open source
                </p>
              </div>
              <ThemeToggle />
            </div>
          </header>

          <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-10">
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/chapters/:id" element={<ChapterPage />} />
            </Routes>
          </main>

          <footer className="mx-auto w-full max-w-4xl px-4 pb-8 text-center text-xs text-[var(--color-text-faint)]">
            Scantrad Auto — usage personnel uniquement. Respectez les droits des auteurs.
          </footer>
        </div>
      </div>
      </ToastProvider>
    </ThemeProvider>
  );
}
