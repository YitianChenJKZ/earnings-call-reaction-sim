import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { BACKEND_URL, type RunResult } from "@/lib/types";
import { RunView } from "./view";

export const dynamic = "force-dynamic";

async function loadRun(id: string): Promise<RunResult | null> {
  try {
    const r = await fetch(`${BACKEND_URL}/api/runs/${id}`, { cache: "no-store" });
    if (r.status === 404) return null;
    if (!r.ok) return null;
    return r.json();
  } catch {
    return null;
  }
}

export async function generateMetadata({ params }: { params: { id: string } }): Promise<Metadata> {
  const run = await loadRun(params.id);
  return {
    title: run ? `${run.ticker} rehearsal` : "Run",
    description: "Predicted sell-side questions from persona-grounded agents.",
  };
}

export default async function RunPage({ params }: { params: { id: string } }) {
  const run = await loadRun(params.id);
  if (!run) notFound();
  return <RunView runId={params.id} initial={run} />;
}
