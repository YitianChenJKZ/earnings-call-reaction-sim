import { useCallback, useEffect, useMemo, useState } from 'react';
import { getMeta, getRun, streamRun } from './api';
import type { AnalystResult, Meta } from './types';
import { DISCLAIMER } from './types';
import { Landing } from './components/Landing';
import { NetworkCanvas, sentimentColor } from './components/NetworkCanvas';
import { PersonaSheet } from './components/PersonaSheet';
import { drawShareCard } from './components/ShareCard';

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [ticker, setTicker] = useState('NVDA');
  const [analysts, setAnalysts] = useState<AnalystResult[]>([]);
  const [temperature, setTemperature] = useState<number | null>(null);
  const [status, setStatus] = useState<string>('idle');
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 720px)').matches);

  useEffect(() => {
    void getMeta()
      .then(setMeta)
      .catch(() => setMeta({ headline: '', disclaimer: DISCLAIMER, model_cutoff: '2026-02-16' }));
    const mq = window.matchMedia('(max-width: 720px)');
    const on = () => setMobile(mq.matches);
    mq.addEventListener('change', on);
    const params = new URLSearchParams(window.location.search);
    const existing = params.get('run');
    if (existing) {
      setRunId(existing);
      void getRun(existing).then((r) => {
        setTicker(r.ticker);
        setAnalysts(r.analysts || []);
        setTemperature(r.temperature);
        setStatus(r.status);
      });
    }
    return () => mq.removeEventListener('change', on);
  }, []);

  useEffect(() => {
    if (!runId) return;
    return streamRun(runId, (event, data) => {
      if (event === 'snapshot' || event === 'done') {
        const analystsIn = (data.analysts as AnalystResult[]) || [];
        if (analystsIn.length) setAnalysts(analystsIn);
        if (typeof data.temperature === 'number') setTemperature(data.temperature);
        if (typeof data.ticker === 'string') setTicker(data.ticker);
        if (typeof data.status === 'string') setStatus(data.status);
        if (data.error) setError(String(data.error));
      }
      if (event === 'roster') {
        const roster = (data.analysts as AnalystResult['persona'][]) || [];
        if (roster.length && roster[0] && 'name' in roster[0]) {
          setAnalysts(
            roster.map((p) => ({
              slug: p.slug,
              persona: p,
              questions: [],
              sentiment: null,
              adjectives: [],
            })),
          );
        }
        setStatus('running');
      }
      if (event === 'analyst_done' || event === 'analyst_error') {
        const slug = String(data.analyst_slug || '');
        setAnalysts((prev) =>
          prev.map((a) =>
            a.slug === slug
              ? {
                  ...a,
                  questions: (data.questions as string[]) || [],
                  sentiment: (data.sentiment as number) ?? a.sentiment,
                  adjectives: (data.adjectives as string[]) || [],
                  error: (data.error as string) || null,
                }
              : a,
          ),
        );
      }
      if (event === 'temperature' && typeof data.value === 'number') {
        setTemperature(data.value);
      }
      if (event === 'run_failed') setError(String(data.error || 'run failed'));
    });
  }, [runId]);

  const onStart = useCallback((id: string, t: string) => {
    setRunId(id);
    setTicker(t);
    setError(null);
    setSelected(null);
    setStatus('queued');
    const url = new URL(window.location.href);
    url.searchParams.set('run', id);
    window.history.replaceState({}, '', url);
  }, []);

  const selectedAnalyst = useMemo(
    () => analysts.find((a) => a.slug === selected) || null,
    [analysts, selected],
  );

  const share = async () => {
    if (!runId) return;
    const url = `${window.location.origin}/share/${runId}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      /* download still happens */
    }
    const href = drawShareCard(ticker, temperature, analysts);
    if (!href) return;
    const a = document.createElement('a');
    a.href = href;
    a.download = `${ticker}-call-temperature.png`;
    a.click();
  };

  const running = status === 'queued' || status === 'running';

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          Call temperature
          <span>grounded sell-side Q&amp;A</span>
        </div>
      </header>
      <div className="stage-wrap">
        {!runId && <Landing onStart={onStart} />}
        {runId && (
          <>
            <NetworkCanvas
              ticker={ticker}
              analysts={analysts}
              selected={selected}
              onSelect={setSelected}
              pulse={running}
            />
            <div className="dial">
              <div className="label">call temperature</div>
              <div className="value" style={{ color: sentimentColor(temperature) }}>
                {temperature == null ? '—' : temperature.toFixed(1)}
              </div>
            </div>
            <div className="share-bar">
              <button type="button" data-testid="share-btn" onClick={() => void share()}>
                {copied ? 'Link copied' : 'Share this simulation'}
              </button>
            </div>
            <div className="name-rail" data-testid="name-rail">
              {analysts.map((a) => (
                <button
                  key={a.slug}
                  type="button"
                  aria-pressed={selected === a.slug}
                  data-testid={`persona-${a.slug}`}
                  onClick={() => setSelected(a.slug)}
                >
                  {a.persona.name.split(' ').slice(-1)[0]}
                </button>
              ))}
            </div>
            {selectedAnalyst && (
              <PersonaSheet analyst={selectedAnalyst} onClose={() => setSelected(null)} mobile={mobile} />
            )}
          </>
        )}
        {error && <div className="error-banner">{error}</div>}
      </div>
      <footer className="footer">
        <span>{DISCLAIMER}</span>
        <span className="num" style={{ marginLeft: 'auto' }}>
          {meta?.headline}
        </span>
      </footer>
    </div>
  );
}
