import { DISCLAIMER } from '../types';
import type { AnalystResult } from '../types';
import { sentimentColor } from './NetworkCanvas';

export function drawShareCard(
  ticker: string,
  temperature: number | null,
  analysts: AnalystResult[],
): string {
  const canvas = document.createElement('canvas');
  canvas.width = 1200;
  canvas.height = 630;
  const ctx = canvas.getContext('2d');
  if (!ctx) return '';
  ctx.fillStyle = '#0c0d0b';
  ctx.fillRect(0, 0, 1200, 630);
  ctx.fillStyle = '#efe8d8';
  ctx.font = '500 22px Fraunces, Georgia, serif';
  ctx.fillText('Call temperature', 64, 72);
  ctx.font = '600 72px Fraunces, Georgia, serif';
  ctx.fillText(ticker, 64, 160);
  const t = temperature == null ? '—' : temperature.toFixed(1);
  ctx.fillStyle = sentimentColor(temperature);
  ctx.font = '600 96px "IBM Plex Mono", monospace';
  ctx.fillText(`${t}`, 64, 280);
  ctx.fillStyle = '#8a8474';
  ctx.font = '16px "IBM Plex Mono", monospace';
  ctx.fillText('/ 10  overall sentiment', 64, 318);
  const spicy = analysts
    .filter((a) => a.questions.length)
    .sort((a, b) => Math.abs((b.sentiment ?? 5) - 5) - Math.abs((a.sentiment ?? 5) - 5))
    .slice(0, 3)
    .map((a) => ({ q: a.questions[0], name: a.persona.name }));
  ctx.fillStyle = '#efe8d8';
  ctx.font = '20px Fraunces, Georgia, serif';
  spicy.forEach((item, i) => {
    const line = `${item.name}: ${item.q}`;
    ctx.fillText(line.length > 88 ? `${line.slice(0, 86)}…` : line, 64, 390 + i * 42);
  });
  ctx.fillStyle = '#8a8474';
  ctx.font = '14px "IBM Plex Mono", monospace';
  ctx.fillText(DISCLAIMER, 64, 580);
  return canvas.toDataURL('image/png');
}
