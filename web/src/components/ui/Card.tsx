/**
 * Carte glassmorphism avec spotlight qui suit le curseur (variables CSS
 * mises à jour via ref, sans re-render) — purement visuel.
 */

import { useCallback, useRef } from "react";
import type { HTMLAttributes, ReactNode, MouseEvent } from "react";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
}

export function Card({ children, className, ...rest }: CardProps) {
  const ref = useRef<HTMLDivElement>(null);

  const onMouseMove = useCallback((event: MouseEvent<HTMLDivElement>) => {
    const node = ref.current;
    if (!node) return;
    const rect = node.getBoundingClientRect();
    node.style.setProperty("--spot-x", `${event.clientX - rect.left}px`);
    node.style.setProperty("--spot-y", `${event.clientY - rect.top}px`);
  }, []);

  return (
    <div
      ref={ref}
      onMouseMove={onMouseMove}
      className={`glass-card ${className ?? ""}`}
      {...rest}
    >
      {children}
    </div>
  );
}
