import { LandingForm } from "@/components/LandingForm";
import { BACKEND_URL, type TickerInfo } from "@/lib/types";

export const dynamic = "force-dynamic";

async function loadTickers(): Promise<{ tickers: TickerInfo[]; cutoff: string }> {
  try {
    const r = await fetch(`${BACKEND_URL}/api/tickers`, { cache: "no-store" });
    if (!r.ok) return { tickers: [], cutoff: "2026-02-16" };
    const data = await r.json();
    return { tickers: data.tickers || [], cutoff: data.model_cutoff || "2026-02-16" };
  } catch {
    return { tickers: [], cutoff: "2026-02-16" };
  }
}

export default async function HomePage() {
  const { tickers, cutoff } = await loadTickers();
  return (
    <div data-testid="landing">
      <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Public demo</p>
      <h1 className="mt-5 max-w-3xl font-serif text-4xl leading-[1.15] sm:text-6xl">
        Rehearse your earnings call against the analysts who&apos;ll actually be on it
      </h1>
      <p className="mt-6 max-w-2xl text-sm leading-7 text-muted">
        Paste prepared remarks. We build persona cards for the sell-side who cover the ticker,
        generate their likely questions, and — in eval mode — score them against what they really
        asked. The accuracy table is the product.
      </p>
      {tickers.length === 0 ? (
        <p className="mt-12 text-sm text-accent">
          No tickers with personas are loaded. Start the API and seed ACME.
        </p>
      ) : (
        <LandingForm tickers={tickers} cutoff={cutoff} />
      )}
    </div>
  );
}
