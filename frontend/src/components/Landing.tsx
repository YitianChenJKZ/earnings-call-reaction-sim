import { useEffect, useState } from 'react';
import { createRun, getSample, uploadRun } from '../api';

interface Props {
  onStart: (runId: string, ticker: string) => void;
}

export function Landing({ onStart }: Props) {
  const [ticker, setTicker] = useState('NVDA');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [hot, setHot] = useState(false);

  useEffect(() => {
    const prevent = (e: DragEvent) => e.preventDefault();
    window.addEventListener('dragover', prevent);
    window.addEventListener('drop', prevent);
    return () => {
      window.removeEventListener('dragover', prevent);
      window.removeEventListener('drop', prevent);
    };
  }, []);

  const sample = async () => {
    setBusy(true);
    setErr(null);
    try {
      const doc = await getSample(ticker);
      const { run_id } = await createRun(doc.ticker, doc.prepared_remarks);
      onStart(run_id, doc.ticker);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Could not start');
    } finally {
      setBusy(false);
    }
  };

  const onFile = async (file: File) => {
    setBusy(true);
    setErr(null);
    try {
      const { run_id } = await uploadRun(ticker, file);
      onStart(run_id, ticker);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Upload failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="landing">
      <div className="landing-card">
        <div className="kicker">Sell-side desk · grounded personas</div>
        <h1>What will they actually ask?</h1>
        <p className="lede">
          Real covering analysts, grounded in years of their own Q&amp;A, react to prepared remarks
          before the call starts.
        </p>
        <div className="tickers" role="group" aria-label="Company">
          {['NVDA', 'TSLA'].map((t) => (
            <button key={t} type="button" aria-pressed={ticker === t} onClick={() => setTicker(t)}>
              {t}
            </button>
          ))}
        </div>
        <button type="button" className="primary" data-testid="sample-btn" onClick={sample} disabled={busy}>
          {busy ? 'Running…' : 'Try the sample earnings call'}
        </button>
        <div
          className={`drop${hot ? ' hot' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setHot(true);
          }}
          onDragLeave={() => setHot(false)}
          onDrop={(e) => {
            e.preventDefault();
            setHot(false);
            const f = e.dataTransfer.files[0];
            if (f) void onFile(f);
          }}
        >
          or drop a PDF / TXT / MD of prepared remarks
          <label>
            Choose file
            <input
              type="file"
              accept=".pdf,.txt,.md,.markdown"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void onFile(f);
              }}
            />
          </label>
        </div>
        {err && <p className="disclaimer">{err}</p>}
      </div>
    </div>
  );
}
