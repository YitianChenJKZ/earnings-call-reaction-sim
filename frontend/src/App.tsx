import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { getHealth, getMeta, getRun, streamRun, uploadShareCard } from './api';
import type { AnalystResult, Meta } from './types';
import { DISCLAIMER } from './types';
import { sentimentColor } from './color';
import { Landing } from './components/Landing';
import { TerrainStage } from './components/TerrainStage';
import { PersonaSheet } from './components/PersonaSheet';
import { ShareMenu } from './components/ShareMenu';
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
  const [shareOpen, setShareOpen] = useState(false);
  const [offlineDemo, setOfflineDemo] = useState(false);
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 720px)').matches);
  const snapshotRef = useRef<(() => string | null) | null>(null);
  // runs started in this session — the ?run= restore path must never
  // overwrite a stored share card with a snapshot-less one
  const startedHereRef = useRef<string | null>(null);
  // bumped when TerrainView (re)registers its snapshot fn, so the completion
  // upload re-runs and upgrades a terrain-less card once the 3-D view mounts
  const [snapshotReady, setSnapshotReady] = useState(0);

  const onSnapshot = useCallback((fn: () => string | null) => {
    snapshotRef.current = fn;
    setSnapshotReady((n) => n + 1);
  }, []);

  const getSnapshot = useCallback(() => snapshotRef.current?.() ?? null, []);

  useEffect(() => {
    void getMeta()
      .then(setMeta)
      .catch(() => setMeta({ headline: '', disclaimer: DISCLAIMER, model_cutoff: '2026-02-16' }));
    void getHealth()
      .then((h) => {
        if (!h.live) setOfflineDemo(true);
      })
      .catch(() => undefined);
    const mq = window.matchMedia('(max-width: 720px)');
    const on = () => setMobile(mq.matches);
    mq.addEventListener('change', on);
    const params = new URLSearchParams(window.location.search);
    const existing = params.get('run');
    if (existing) {
      setRunId(existing);
      void getRun(existing)
        .then((r) => {
          setTicker(r.ticker);
          setAnalysts(r.analysts || []);
          setTemperature(r.temperature);
          setStatus(r.status);
          if (r.fixture) setOfflineDemo(true);
        })
        .catch(() => {
          setRunId(null);
          setError('That simulation was not found — it may have expired.');
          const url = new URL(window.location.href);
          url.searchParams.delete('run');
          window.history.replaceState({}, '', url);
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
        if (data.fixture === true) setOfflineDemo(true);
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
    startedHereRef.current = id;
    setRunId(id);
    setTicker(t);
    setError(null);
    setSelected(null);
    setShareOpen(false);
    setStatus('queued');
    const url = new URL(window.location.href);
    url.searchParams.set('run', id);
    window.history.replaceState({}, '', url);
  }, []);

  const onHome = useCallback(() => {
    setRunId(null);
    setAnalysts([]);
    setTemperature(null);
    setStatus('idle');
    setSelected(null);
    setShareOpen(false);
    setError(null);
    const url = new URL(window.location.href);
    url.searchParams.delete('run');
    window.history.replaceState({}, '', url);
  }, []);

  useEffect(() => {
    if (!runId || status !== 'completed' || !analysts.some((a) => a.questions.length)) return;
    // only for runs started here — restoring ?run= must not clobber the card
    if (startedHereRef.current !== runId) return;
    const terrainPng = getSnapshot();
    void drawShareCard(ticker, temperature, analysts, terrainPng).then((href) => {
      if (href) void uploadShareCard(runId, href);
    });
    // snapshotReady re-runs this to upgrade the card once the 3-D view mounts
  }, [runId, status, ticker, temperature, analysts, getSnapshot, snapshotReady]);

  const selectedAnalyst = useMemo(
    () => analysts.find((a) => a.slug === selected) || null,
    [analysts, selected],
  );

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          Call temperature
          <span>grounded sell-side Q&amp;A</span>
        </div>
        {offlineDemo && (
          <span className="fixture-badge" data-testid="fixture-badge">
            offline demo mode — canned output
          </span>
        )}
      </header>
      <div className="stage-wrap">
        {!runId && <Landing onStart={onStart} />}
        {runId && (
          <>
            <TerrainStage
              analysts={analysts}
              selected={selected}
              onSelect={setSelected}
              onSnapshot={onSnapshot}
            />
            <div className="dial">
              <div className="label">call temperature</div>
              <div className="value" style={{ color: sentimentColor(temperature) }}>
                {temperature == null ? '—' : temperature.toFixed(1)}
              </div>
            </div>
            <div className="share-bar">
              <div className="share-bar-row">
                <button
                  type="button"
                  data-testid="home-btn"
                  onClick={onHome}
                >
                  Home
                </button>
                <button
                  type="button"
                  data-testid="share-btn"
                  aria-expanded={shareOpen}
                  aria-haspopup="menu"
                  onClick={() => setShareOpen((open) => !open)}
                >
                  Share this simulation
                </button>
              </div>
              {shareOpen && runId && (
                <ShareMenu
                  runId={runId}
                  ticker={ticker}
                  temperature={temperature}
                  analysts={analysts}
                  onClose={() => setShareOpen(false)}
                  getSnapshot={getSnapshot}
                />
              )}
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
