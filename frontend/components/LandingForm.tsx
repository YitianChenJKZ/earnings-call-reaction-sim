"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { parseApiError, type TickerInfo } from "@/lib/types";

export function LandingForm({
  tickers,
  cutoff,
}: {
  tickers: TickerInfo[];
  cutoff: string;
}) {
  const router = useRouter();
  const defaultTicker = tickers[0]?.ticker || "ACME";
  const [ticker, setTicker] = useState(defaultTicker);
  const [remarks, setRemarks] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const meta = useMemo(() => tickers.find((t) => t.ticker === ticker), [tickers, ticker]);

  useEffect(() => {
    if (!tickers.some((t) => t.ticker === ticker) && tickers[0]) {
      setTicker(tickers[0].ticker);
    }
  }, [tickers, ticker]);

  async function loadSample() {
    setError(null);
    const r = await fetch(`/api/sample?ticker=${ticker}`);
    if (!r.ok) {
      setError("Could not load sample remarks.");
      return;
    }
    const data = await r.json();
    setTicker(data.ticker);
    setRemarks(data.prepared_remarks);
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await fetch("/api/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ticker, prepared_remarks: remarks, seeds: 3 }),
      });
      const data = await r.json();
      if (!r.ok) {
        const err = parseApiError(data, "Could not start run");
        if (["invite_required", "invite_invalid", "daily_cap", "monthly_budget"].includes(err.code)) {
          router.push(`/quota?code=${encodeURIComponent(err.code)}&msg=${encodeURIComponent(err.detail)}`);
          return;
        }
        setError(err.detail);
        return;
      }
      router.push(`/run/${data.run_id}`);
    } catch {
      setError("Network error starting the run.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-12" data-testid="landing-form">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-4">
        <label className="block">
          <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Ticker</span>
          <select
            className="mt-2 block bg-transparent font-mono text-sm uppercase tracking-ticker text-paper outline-none"
            value={ticker}
            onChange={(e) => setTicker(e.target.value)}
            aria-label="Ticker"
            data-testid="ticker-select"
          >
            {tickers.map((t) => (
              <option key={t.ticker} value={t.ticker} className="bg-ink">
                {t.ticker}
              </option>
            ))}
          </select>
        </label>
        <p className="text-xs text-muted">
          {meta ? `${meta.n_personas} personas · ${meta.n_transcripts} calls` : "No personas"}
        </p>
        <button
          type="button"
          onClick={loadSample}
          data-testid="use-sample"
          className="font-mono text-[11px] uppercase tracking-[0.14em] text-accent hover:underline"
        >
          Use sample remarks
        </button>
      </div>

      <label className="mt-8 block">
        <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
          Prepared remarks
        </span>
        <textarea
          required
          minLength={40}
          rows={14}
          value={remarks}
          onChange={(e) => setRemarks(e.target.value)}
          placeholder="Paste the prepared remarks. We do not send this to the browser’s network besides our API."
          className="mt-3 w-full resize-y bg-transparent text-[15px] leading-7 text-paper outline-none placeholder:text-muted/60"
          data-testid="remarks-input"
        />
      </label>

      <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-line pt-6">
        <p className="max-w-md text-xs leading-5 text-muted">
          Eval transcripts must post-date the model cutoff ({cutoff}). Runs require an invite
          cookie and are quota-capped.
        </p>
        <button
          type="submit"
          disabled={busy || !remarks.trim()}
          data-testid="run-simulation"
          className="font-mono text-[11px] uppercase tracking-[0.16em] text-ink bg-accent px-5 py-3 disabled:opacity-40"
        >
          {busy ? "Starting…" : "Run simulation"}
        </button>
      </div>
      {error ? (
        <p className="mt-4 text-sm text-accent" role="alert">
          {error}
        </p>
      ) : null}
    </form>
  );
}
