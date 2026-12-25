export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2.5 font-display text-xl font-semibold tracking-tight ${className}`}>
      <svg viewBox="0 0 28 28" className="size-7" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden>
        <ellipse cx="14" cy="14" rx="12" ry="12" /><ellipse cx="14" cy="14" rx="7" ry="12" /><ellipse cx="14" cy="14" rx="2.2" ry="12" stroke="var(--color-eosin)" />
      </svg>
      Meridian
    </span>
  );
}
