import { DISCLAIMER } from '../types';
import type { AnalystResult } from '../types';
import { sentimentColor } from '../color';

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

export async function drawShareCard(
  ticker: string,
  temperature: number | null,
  analysts: AnalystResult[],
  terrainPng?: string | null,
): Promise<string> {
  const canvas = document.createElement('canvas');
  canvas.width = 1200;
  canvas.height = 630;
  const ctx = canvas.getContext('2d');
  if (!ctx) return '';
  const terrainImg = terrainPng ? await loadImage(terrainPng) : null;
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
  const maxLen = terrainImg ? 50 : 88;
  spicy.forEach((item, i) => {
    const line = `${item.name}: ${item.q}`;
    ctx.fillText(line.length > maxLen ? `${line.slice(0, maxLen - 2)}…` : line, 64, 390 + i * 42);
  });
  if (terrainImg) {
    const px = 640;
    const py = 48;
    const pw = 1168 - px;
    const ph = 500 - py;
    ctx.save();
    ctx.beginPath();
    ctx.rect(px, py, pw, ph);
    ctx.clip();
    // cover-fit
    const scale = Math.max(pw / terrainImg.width, ph / terrainImg.height);
    const dw = terrainImg.width * scale;
    const dh = terrainImg.height * scale;
    ctx.drawImage(terrainImg, px + (pw - dw) / 2, py + (ph - dh) / 2, dw, dh);
    ctx.fillStyle = 'rgba(12, 13, 11, 0.22)';
    ctx.fillRect(px, py, pw, ph);
    ctx.restore();
    ctx.strokeStyle = '#2a2c24';
    ctx.lineWidth = 1;
    ctx.strokeRect(px + 0.5, py + 0.5, pw - 1, ph - 1);
  }
  ctx.fillStyle = '#8a8474';
  ctx.font = '14px "IBM Plex Mono", monospace';
  ctx.fillText(DISCLAIMER, 64, 580);
  return canvas.toDataURL('image/png');
}
