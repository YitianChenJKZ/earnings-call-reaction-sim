import { BACKEND_URL } from "@/lib/types";

export async function MockBanner() {
  let fixture = true;
  try {
    const r = await fetch(`${BACKEND_URL}/health`, { cache: "no-store" });
    if (r.ok) {
      const data = await r.json();
      fixture = Boolean(data.fixture_mode);
    }
  } catch {
    fixture = true;
  }
  if (!fixture) return null;
  return (
    <div
      data-testid="mock-banner"
      className="border-b border-line bg-ink px-6 py-2 text-center font-mono text-[10px] uppercase tracking-[0.16em] text-accent"
    >
      Mock mode — fixture LLM, no OpenAI calls. Set OPENAI_API_KEY and FIXTURE_MODE=0 for live
      predictions.
    </div>
  );
}
