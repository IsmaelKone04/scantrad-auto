/** Skeleton loader générique — remplace les textes "Chargement…". */

interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className }: SkeletonProps) {
  return <div className={`skeleton ${className ?? "h-4 w-full"}`} aria-hidden />;
}

export function SkeletonBlock() {
  return (
    <div className="glass-card space-y-3 p-5">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-3 w-2/3" />
      <Skeleton className="h-9 w-full" />
    </div>
  );
}
