import type { Meta, RunResult, SampleDoc } from './types';

export async function getHealth(): Promise<{ ok: boolean; live: boolean }> {
  const r = await fetch('/health');
  if (!r.ok) throw new Error('health');
  return r.json();
}

export async function getMeta(): Promise<Meta> {
  const r = await fetch('/api/meta');
  if (!r.ok) throw new Error('meta');
  return r.json();
}

export async function getSample(ticker = 'NVDA'): Promise<SampleDoc> {
  const r = await fetch(`/api/sample?ticker=${ticker}`);
  if (!r.ok) throw new Error('sample');
  return r.json();
}

export async function createRun(ticker: string, remarks: string): Promise<{ run_id: string }> {
  const r = await fetch('/api/runs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticker, prepared_remarks: remarks, grounded: true }),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    throw new Error(err.detail?.detail || err.detail || r.statusText);
  }
  return r.json();
}

export async function uploadRun(ticker: string, file: File): Promise<{ run_id: string }> {
  const body = new FormData();
  body.append('ticker', ticker);
  body.append('file', file);
  const r = await fetch('/api/runs/upload', { method: 'POST', body });
  if (!r.ok) throw new Error('upload failed');
  return r.json();
}

export async function getRun(id: string): Promise<RunResult> {
  const r = await fetch(`/api/runs/${id}`);
  if (!r.ok) throw new Error('run');
  return r.json();
}

export async function uploadShareCard(runId: string, dataUrl: string): Promise<void> {
  const blob = await (await fetch(dataUrl)).blob();
  const body = new FormData();
  body.append('file', blob, 'og.png');
  await fetch(`/api/runs/${runId}/card`, { method: 'POST', body });
}

export function streamRun(id: string, onEvent: (event: string, data: Record<string, unknown>) => void): () => void {
  const es = new EventSource(`/api/runs/${id}/stream`);
  const handler = (event: string) => (e: MessageEvent) => {
    try {
      onEvent(event, JSON.parse(e.data || '{}'));
    } catch {
      onEvent(event, {});
    }
  };
  for (const ev of ['snapshot', 'roster', 'analyst_done', 'analyst_error', 'temperature', 'done', 'run_failed', 'ping']) {
    es.addEventListener(ev, handler(ev));
  }
  return () => es.close();
}
