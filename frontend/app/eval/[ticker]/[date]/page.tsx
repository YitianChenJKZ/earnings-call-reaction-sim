import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Metric } from "@/components/Marks";
import { BACKEND_URL, type EvalReport } from "@/lib/types";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

async function loadEval(ticker: string, date: string): Promise<EvalReport | null> {
  try {
    const r = await fetch(`${BACKEND_URL}/api/eval/${ticker}/${date}?baselines=true`, {
      cache: "no-store",
    });
    if (r.status === 404) return null;
    if (!r.ok) return null;
    return r.json();
  } catch {
    return null;
  }
}

export async function generateMetadata({
  params,
}: {
  params: { ticker: string; date: string };
}): Promise<Metadata> {
  return {
    title: `${params.ticker.toUpperCase()} eval ${params.date}`,
    description: "Persona-grounded question prediction vs. what analysts actually asked.",
  };
}

function pct(n: number) {
  return `${Math.round(n * 100)}%`;
}

export default async function EvalPage({
  params,
}: {
  params: { ticker: string; date: string };
}) {
  const report = await loadEval(params.ticker, params.date);
  if (!report) notFound();
  const matchedReal = new Set(report.persona.matches.map((m) => m.real));
  const matchedSim = new Set(report.persona.matches.map((m) => m.simulated));

  return (
    <div data-testid="eval-report">
      <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
        Eval mode · post-cutoff only · {report.model_cutoff} cutoff
      </p>
      <h1 className="mt-4 font-serif text-4xl italic sm:text-5xl">
        {report.ticker} {report.quarter}
      </h1>
      <p className="mt-3 text-sm text-muted">
        {report.call_date} · scored at cosine 0.80 · {report.method}
      </p>

      <div className="mt-10 grid grid-cols-1 gap-10 border-y border-line py-10 sm:grid-cols-3">
        <Metric label="Coverage" value={pct(report.persona.coverage)} hint="% of real questions matched" />
        <Metric label="Precision" value={pct(report.persona.precision)} hint="% of predicted questions matched" />
        <Metric
          label="Attribution"
          value={pct(report.persona.attribution)}
          hint="of matches, same asker"
        />
      </div>

      <section className="mt-12">
        <h2 className="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">
          Persona vs. baselines (0.80)
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <thead>
              <tr className="border-b border-line font-mono text-[10px] uppercase tracking-[0.14em] text-muted">
                <th className="py-2 font-normal">Method</th>
                <th className="py-2 font-normal">Coverage</th>
                <th className="py-2 font-normal">Precision</th>
                <th className="py-2 font-normal">Attribution</th>
              </tr>
            </thead>
            <tbody>
              {[
                ["persona", report.persona],
                ["generic", report.generic],
                ["single-shot", report.single_shot],
              ].map(([label, m]) =>
                m ? (
                  <tr key={String(label)} className="border-b border-line">
                    <td className="py-3">{String(label)}</td>
                    <td className="py-3 font-mono">{pct((m as EvalReport["persona"]).coverage)}</td>
                    <td className="py-3 font-mono">{pct((m as EvalReport["persona"]).precision)}</td>
                    <td className="py-3 font-mono">{pct((m as EvalReport["persona"]).attribution)}</td>
                  </tr>
                ) : null
              )}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted">
          Sweep is reported, not selected. Headline threshold is always 0.80.
        </p>
      </section>

      <section className="mt-14 grid grid-cols-1 gap-12 md:grid-cols-2">
        <div>
          <h2 className="font-mono text-[11px] uppercase tracking-[0.16em] text-accent">Predicted</h2>
          <ul className="mt-5 space-y-6">
            {(report.predicted || []).map((q, i) => (
              <li
                key={`p-${q.slug}-${i}`}
                className={matchedSim.has(q.text) ? "border-l border-accent pl-4" : "border-l border-transparent pl-4"}
              >
                <p className="font-mono text-[10px] uppercase tracking-ticker text-muted">
                  {q.asker} · {q.firm}
                </p>
                <p className="mt-1 text-[15px] leading-7">{q.text}</p>
              </li>
            ))}
          </ul>
          {(report.predicted || []).length === 0 ? (
            <p className="mt-4 text-sm text-muted">No predicted questions stored for this call.</p>
          ) : null}
        </div>
        <div>
          <h2 className="font-mono text-[11px] uppercase tracking-[0.16em] text-accent">Actually asked</h2>
          <ul className="mt-5 space-y-6">
            {report.real_qa.map((q, i) => {
              const hit = matchedReal.has(q.question);
              const pair = report.persona.matches.find((m) => m.real === q.question);
              return (
                <li key={i} className={hit ? "border-l border-accent pl-4" : "pl-4 border-l border-transparent"}>
                  <p className="font-mono text-[10px] uppercase tracking-ticker text-muted">
                    {q.analyst_name} · {q.firm}
                    {pair?.attribution_hit ? " · attributed" : hit ? " · matched, other asker" : ""}
                  </p>
                  <p className="mt-1 text-[15px] leading-7">{q.question}</p>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <p className="mt-16 max-w-2xl text-xs leading-5 text-muted">
        Leakage rule: this page will not score a call on or before the model cutoff. If the number
        is 40%, it is 40%.{" "}
        <Link href="/" className="text-paper underline-offset-2 hover:underline">
          Run the same remarks
        </Link>
        .
      </p>
    </div>
  );
}
