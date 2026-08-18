import { BACKEND_URL, type TickerInfo } from "@/lib/types";
import Link from "next/link";

export const dynamic = "force-dynamic";

export default async function EvalIndex() {
  let tickers: TickerInfo[] = [];
  try {
    const r = await fetch(`${BACKEND_URL}/api/tickers`, { cache: "no-store" });
    if (r.ok) {
      const data = await r.json();
      tickers = data.tickers || [];
    }
  } catch {
    tickers = [];
  }
  return (
    <div>
      <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">Public</p>
      <h1 className="mt-4 font-serif text-5xl italic">Eval reports</h1>
      <p className="mt-4 max-w-xl text-sm leading-7 text-muted">
        Post-cutoff calls only. No invite required. Numbers are not dressed up.
      </p>
      <ul className="mt-10 border-t border-line">
        {tickers.flatMap((t) =>
          t.dates
            .filter((d) => d >= "2026-01-01")
            .map((d) => (
              <li key={`${t.ticker}-${d}`} className="border-b border-line">
                <Link
                  href={`/eval/${t.ticker}/${d}`}
                  className="flex items-baseline justify-between py-4 text-sm hover:text-accent"
                >
                  <span className="font-mono tracking-ticker">{t.ticker}</span>
                  <span className="font-serif italic">{d}</span>
                </Link>
              </li>
            ))
        )}
      </ul>
    </div>
  );
}
