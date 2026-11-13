/**
 * Boutons partagés : pilule dégradée (primaire) ou glass (secondaire),
 * avec état de chargement intégré. Purement présentationnel — aucune
 * logique métier, props transparentes vers un <button> ou <a>.
 */

import type { ButtonHTMLAttributes, AnchorHTMLAttributes, ReactNode } from "react";

interface SpinnerProps {
  className?: string;
}

function Spinner({ className }: SpinnerProps) {
  return (
    <svg
      className={`animate-spin ${className ?? "h-3.5 w-3.5"}`}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden
    >
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path
        className="opacity-80"
        fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
      />
    </svg>
  );
}

type Variant = "primary" | "secondary";

interface ButtonOwnProps {
  variant?: Variant;
  loading?: boolean;
  children: ReactNode;
}

type ButtonProps = ButtonOwnProps & ButtonHTMLAttributes<HTMLButtonElement>;

export function Button({ variant = "primary", loading = false, disabled, children, className, ...rest }: ButtonProps) {
  const base = variant === "primary" ? "btn-primary" : "btn-secondary";
  return (
    <button
      type="button"
      disabled={disabled || loading}
      className={`${base} text-sm ${className ?? ""}`}
      {...rest}
    >
      {loading && <Spinner />}
      {children}
    </button>
  );
}

type LinkButtonProps = ButtonOwnProps & AnchorHTMLAttributes<HTMLAnchorElement>;

export function LinkButton({ variant = "primary", loading = false, children, className, ...rest }: LinkButtonProps) {
  const base = variant === "primary" ? "btn-primary" : "btn-secondary";
  return (
    <a className={`${base} text-sm ${className ?? ""}`} {...rest}>
      {loading && <Spinner />}
      {children}
    </a>
  );
}
