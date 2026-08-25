import { DISCLAIMER } from '../types';
import type { AnalystResult } from '../types';
import { sentimentColor } from './NetworkCanvas';

interface Props {
  analyst: AnalystResult;
  onClose: () => void;
  mobile: boolean;
}

export function PersonaSheet({ analyst, onClose, mobile }: Props) {
  const p = analyst.persona;
  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} />
      <aside
        className="sheet"
        role="dialog"
        aria-label={p.name}
        style={mobile ? undefined : { top: 72, right: 16 }}
      >
        <h2>{p.name}</h2>
        <div className="firm">
          {p.firm}
          {p.archetype ? ' · desk archetype' : ''}
        </div>
        <div className="num" style={{ color: sentimentColor(analyst.sentiment), fontSize: 22 }}>
          {analyst.sentiment == null ? '—' : analyst.sentiment.toFixed(1)}
          <span style={{ color: 'var(--muted)', fontSize: 12 }}> / 10 sentiment</span>
        </div>
        {analyst.adjectives?.length === 3 && (
          <div className="adjectives">
            {analyst.adjectives.map((a) => (
              <span key={a}>{a}</span>
            ))}
          </div>
        )}
        <ol>
          {(analyst.questions || []).map((q) => (
            <li key={q}>{q}</li>
          ))}
        </ol>
        {analyst.error && <p className="disclaimer">{analyst.error}</p>}
        <p className="disclaimer">{DISCLAIMER}</p>
        <button type="button" onClick={onClose}>
          Close
        </button>
      </aside>
    </>
  );
}
