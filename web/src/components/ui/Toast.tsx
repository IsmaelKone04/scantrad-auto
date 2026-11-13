/**
 * Notifications toast discrètes — remplace window.alert().
 * Couche purement présentationnelle : ne touche à aucun état métier,
 * juste à la façon dont les messages d'erreur/succès sont affichés.
 */

import { createContext, useCallback, useContext, useRef, useState } from "react";
import type { ReactNode } from "react";

interface Toast {
  id: number;
  kind: "error" | "success" | "info";
  message: string;
}

interface ToastContextValue {
  error: (message: string) => void;
  success: (message: string) => void;
  info: (message: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const counter = useRef(0);

  const push = useCallback((kind: Toast["kind"], message: string) => {
    const id = ++counter.current;
    setToasts((prev) => [...prev, { id, kind, message }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  }, []);

  const value: ToastContextValue = {
    error: (message) => push("error", message),
    success: (message) => push("success", message),
    info: (message) => push("info", message),
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="alert"
            className={`glass-card pointer-events-auto flex items-start gap-2 px-4 py-3 text-sm shadow-lg animate-[toastIn_220ms_ease-out] ${
              toast.kind === "error"
                ? "border-red-500/30 text-red-300"
                : toast.kind === "success"
                  ? "border-emerald-500/30 text-emerald-300"
                  : "text-[var(--color-text-muted)]"
            }`}
          >
            <span aria-hidden>
              {toast.kind === "error" ? "⚠" : toast.kind === "success" ? "✓" : "ℹ"}
            </span>
            <span className="flex-1">{toast.message}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast doit être utilisé dans <ToastProvider>.");
  return ctx;
}
