import { DISCLAIMER } from './types';

export function simulationUrl(runId: string): string {
  return `${window.location.origin}/share/${runId}`;
}

export function shareCaption(ticker: string, temperature: number | null): string {
  const t = temperature == null ? '—' : temperature.toFixed(1);
  return `${ticker} call temperature ${t}/10 — simulated sell-side Q&A`;
}

export function shareIntents(url: string, caption: string): Record<string, string> {
  const text = `${caption}\n${DISCLAIMER}`;
  return {
    linkedin: `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`,
    x: `https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}`,
    facebook: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`,
    threads: `https://www.threads.net/intent/post?text=${encodeURIComponent(`${text}\n${url}`)}`,
    reddit: `https://www.reddit.com/submit?url=${encodeURIComponent(url)}&title=${encodeURIComponent(caption)}`,
    email: `mailto:?subject=${encodeURIComponent(caption)}&body=${encodeURIComponent(`${text}\n\n${url}`)}`,
  };
}

export function isLocalHost(hostname = window.location.hostname): boolean {
  return hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]';
}
