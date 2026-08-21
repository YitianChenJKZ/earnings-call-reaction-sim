"use client";

import { useEffect, useState } from "react";
import type { CanonicalQuestion, Persona } from "@/lib/types";
import { ConfidenceBar, ToneLabel } from "./Marks";

export function AnalystCard({
  persona,
  questions,
  error,
  streaming,
}: {
  persona: Persona;
  questions: CanonicalQuestion[];
  error?: string | null;
  streaming?: boolean;
}) {
  return (
    <article className="border-t border-line py-6" data-testid="analyst-card">
      <header className="flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h2 className="font-serif text-2xl italic leading-tight">{persona.name}</h2>
          <p className="mt-1 font-mono text-[11px] uppercase tracking-ticker text-muted">
            {persona.firm}
          </p>
        </div>
        <p className="max-w-sm text-right text-xs text-muted">{persona.coverage_focus}</p>
      </header>
      {error ? (
        <p className="mt-4 text-sm text-accent" role="alert">
          Analyst skipped — {error}
        </p>
      ) : null}
      <ol className="mt-5 space-y-5">
        {questions.map((q, i) => (
          <li key={`${q.text}-${i}`} className="stream-in">
            <div className="flex items-baseline justify-between gap-4">
              <ToneLabel tone={q.tone} />
              <ConfidenceBar value={q.confidence} />
            </div>
            <p className="mt-2 text-[15px] leading-7">{q.text}</p>
            <p className="mt-1 text-xs leading-5 text-muted">{q.rationale}</p>
          </li>
        ))}
        {streaming && questions.length === 0 && !error ? (
          <li className="font-mono text-[11px] text-muted">Listening…</li>
        ) : null}
      </ol>
    </article>
  );
}

export function CountUp({ value, duration = 700 }: { value: number; duration?: number }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    const reduce =
      typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) {
      setN(value);
      return;
    }
    const start = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / duration);
      setN(value * p);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, duration]);
  return <span className="tabular-nums">{Math.round(n)}</span>;
}
