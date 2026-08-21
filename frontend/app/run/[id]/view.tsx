"use client";

import { useEffect, useMemo, useState } from "react";
import { AnalystCard, CountUp } from "@/components/AnalystCard";
import type { AnalystResult, CanonicalQuestion, Persona, RunResult } from "@/lib/types";

type RosterPersona = Persona & { slug?: string };

export function RunView({ runId, initial }: { runId: string; initial: RunResult }) {
  const [status, setStatus] = useState(initial.status);
  const [tokens, setTokens] = useState(initial.tokens_used || 0);
  const [error, setError] = useState(initial.error || null);
  const [roster, setRoster] = useState<RosterPersona[]>(
    (initial.analysts || []).map((a) => ({ ...a.persona, slug: a.slug }))
  );
  const [questions, setQuestions] = useState<Record<string, CanonicalQuestion[]>>(() => {
    const m: Record<string, CanonicalQuestion[]> = {};
    for (const a of initial.analysts || []) m[a.slug] = a.questions || [];
    return m;
  });
  const [errors, setErrors] = useState<Record<string, string>>(() => {
    const m: Record<string, string> = {};
    for (const a of initial.analysts || []) if (a.error) m[a.slug] = a.error;
    return m;
  });

  useEffect(() => {
    if (["completed", "partial", "failed"].includes(initial.status)) return;
    const es = new EventSource(`/api/runs/${runId}/stream`);
    const applyAnalysts = (analysts: AnalystResult[]) => {
      setRoster(analysts.map((a) => ({ ...a.persona, slug: a.slug })));
      setQuestions((prev) => {
        const next = { ...prev };
        for (const a of analysts) next[a.slug] = a.questions || [];
        return next;
      });
      setErrors((prev) => {
        const next = { ...prev };
        for (const a of analysts) {
          if (a.error) next[a.slug] = a.error;
        }
        return next;
      });
    };
    es.addEventListener("snapshot", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      if (data.status) setStatus(data.status);
      if (data.tokens_used) setTokens(data.tokens_used);
      if (data.analysts) applyAnalysts(data.analysts);
    });
    es.addEventListener("roster", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      if (data.analysts) {
        setRoster(data.analysts.map((p: Persona) => p));
      }
    });
    es.addEventListener("analyst_done", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setQuestions((prev) => ({ ...prev, [data.analyst_slug]: data.questions || [] }));
    });
    es.addEventListener("analyst_error", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setErrors((prev) => ({ ...prev, [data.analyst_slug]: data.error || "failed" }));
    });
    es.addEventListener("done", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setStatus(data.status || "completed");
      setTokens(data.tokens_used || 0);
      if (data.analysts) applyAnalysts(data.analysts);
      es.close();
    });
    es.addEventListener("error", (ev) => {
      try {
        const data = JSON.parse((ev as MessageEvent).data);
        if (data.error) setError(data.error);
        if (data.status) setStatus(data.status);
      } catch {
        /* EventSource error event is also transport-level */
      }
    });
    return () => es.close();
  }, [runId, initial.status]);

  const doneCount = useMemo(() => {
    const answered = new Set(
      Object.entries(questions)
        .filter(([, qs]) => qs.length > 0)
        .map(([slug]) => slug)
    );
    Object.keys(errors).forEach((s) => answered.add(s));
    return answered.size;
  }, [questions, errors]);

  const live = !["completed", "partial", "failed"].includes(status);

  return (
    <div data-testid="run-view">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6">
        <div>
          <p
            className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent"
            data-testid="run-status"
          >
            {initial.ticker} · {status}
            {initial.fixture_mode ? " · mock" : ""}
          </p>
          <h1 className="mt-3 font-serif text-4xl italic">Predicted Q&amp;A</h1>
        </div>
        <div className="text-right">
          <p className="font-mono text-[11px] text-muted">
            <CountUp value={doneCount} /> / {roster.length} analysts
          </p>
          <p className="mt-1 font-mono text-[11px] text-muted">
            <CountUp value={tokens} /> tokens
          </p>
        </div>
      </div>
      {error ? (
        <p className="mt-6 text-sm text-accent" role="alert">
          {error}
        </p>
      ) : null}
      <div className="mt-2">
        {roster.map((p) => {
          const slug = p.slug || `${p.firm}-${p.name}`;
          return (
            <AnalystCard
              key={slug}
              persona={p}
              questions={questions[slug] || []}
              error={errors[slug]}
              streaming={live}
            />
          );
        })}
      </div>
    </div>
  );
}
