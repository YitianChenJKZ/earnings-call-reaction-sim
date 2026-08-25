import { useEffect, useMemo, useRef, useState } from 'react';
import { uploadShareCard } from '../api';
import { isLocalHost, shareCaption, shareIntents, simulationUrl } from '../share';
import type { AnalystResult } from '../types';
import { drawShareCard } from './ShareCard';

interface Props {
  runId: string;
  ticker: string;
  temperature: number | null;
  analysts: AnalystResult[];
  onClose: () => void;
  getSnapshot?: () => string | null;
}

export function ShareMenu({ runId, ticker, temperature, analysts, onClose, getSnapshot }: Props) {
  const root = useRef<HTMLDivElement>(null);
  const [copied, setCopied] = useState(false);
  const [native, setNative] = useState(false);
  // recapture whenever the terrain can have changed (analyst_done streams in)
  // — a menu opened mid-run must not keep uploading a stale early snapshot
  const snapshot = useMemo(() => getSnapshot?.() ?? null, [getSnapshot, analysts]);
  const url = simulationUrl(runId);
  const caption = shareCaption(ticker, temperature);
  const intents = shareIntents(url, caption);
  const local = isLocalHost();

  useEffect(() => {
    setNative(typeof navigator.share === 'function');
    void drawShareCard(ticker, temperature, analysts, snapshot).then((href) => {
      if (href) void uploadShareCard(runId, href);
    });
  }, [runId, ticker, temperature, analysts, snapshot]);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest('[data-testid="share-btn"]')) return;
      if (root.current && !root.current.contains(t)) onClose();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('mousedown', onDoc);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDoc);
      document.removeEventListener('keydown', onKey);
    };
  }, [onClose]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      /* ignore */
    }
  };

  const download = async (withTerrain: boolean) => {
    const href = await drawShareCard(ticker, temperature, analysts, withTerrain ? snapshot : null);
    if (!href) return;
    const a = document.createElement('a');
    a.href = href;
    a.download = `${ticker}-call-temperature.png`;
    a.click();
  };

  const more = async () => {
    const href = await drawShareCard(ticker, temperature, analysts, snapshot);
    const data: ShareData = { title: caption, text: caption, url };
    if (href && navigator.canShare) {
      const blob = await (await fetch(href)).blob();
      const file = new File([blob], `${ticker}-call-temperature.png`, { type: 'image/png' });
      if (navigator.canShare({ files: [file] })) data.files = [file];
    }
    try {
      await navigator.share(data);
    } catch {
      /* user cancelled */
    }
  };

  return (
    <div className="share-menu" ref={root} role="menu" data-testid="share-menu" aria-label="Share this simulation">
      <a href={intents.linkedin} target="_blank" rel="noopener noreferrer" role="menuitem" data-testid="share-linkedin">
        LinkedIn
      </a>
      <a href={intents.x} target="_blank" rel="noopener noreferrer" role="menuitem" data-testid="share-x">
        X
      </a>
      <a href={intents.facebook} target="_blank" rel="noopener noreferrer" role="menuitem">
        Facebook
      </a>
      <a href={intents.threads} target="_blank" rel="noopener noreferrer" role="menuitem">
        Threads
      </a>
      <a href={intents.reddit} target="_blank" rel="noopener noreferrer" role="menuitem">
        Reddit
      </a>
      <a href={intents.email} role="menuitem">
        Email
      </a>
      <div className="share-sep" />
      <button type="button" role="menuitem" onClick={() => void copy()}>
        {copied ? 'Link copied' : 'Copy link'}
      </button>
      <button type="button" role="menuitem" data-testid="share-download" onClick={() => void download(false)}>
        Download image
      </button>
      {snapshot && (
        <button
          type="button"
          role="menuitem"
          data-testid="share-download-terrain"
          onClick={() => void download(true)}
        >
          Download terrain card
        </button>
      )}
      {native && (
        <button type="button" role="menuitem" onClick={() => void more()}>
          More…
        </button>
      )}
      {local && (
        <p className="share-hint">
          LinkedIn and X unfurl a public URL. Locally, download the image to attach.
        </p>
      )}
    </div>
  );
}
