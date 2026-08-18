export function ToneLabel({ tone }: { tone: string }) {
  return (
    <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-accent">
      {tone}
    </span>
  );
}

export function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(100, Math.round(value * 100)));
  return (
    <div
      className="flex items-center gap-3"
      role="meter"
      aria-label="confidence"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
    >
      <div className="h-px flex-1 bg-line">
        <div className="h-px bg-accent" style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono text-[10px] tabular-nums text-muted">{pct}%</span>
    </div>
  );
}

export function Metric({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <div className="min-w-0">
      <div className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">{label}</div>
      <div className="mt-1 font-serif text-4xl italic leading-none text-paper sm:text-5xl">{value}</div>
      {hint ? <div className="mt-2 text-xs text-muted">{hint}</div> : null}
    </div>
  );
}
