import { contours } from 'd3';
import { useEffect, useRef } from 'react';
import type { AnalystResult } from '../types';
import { GRID } from '../terrain/field';
import { sentimentColor } from '../color';

interface Props {
  analysts: AnalystResult[];
  field: Float32Array;
  selected: string | null;
  onSelect: (slug: string | null) => void;
}

const THRESHOLDS = Array.from({ length: 12 }, (_, k) => (10 * (k + 0.5)) / 12);

interface Placed {
  slug: string;
  label: string;
  px: number;
  py: number;
  stance: number | null;
}

export function TerrainMap2D({ analysts, field, selected, onSelect }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const placedRef = useRef<Placed[]>([]);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!wrap || !canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      const width = Math.max(1, wrap.clientWidth);
      const height = Math.max(1, wrap.clientHeight);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      const small = width < 480;
      const margin = { top: small ? 14 : 20, right: small ? 14 : 20, bottom: small ? 34 : 40, left: small ? 34 : 44 };
      const plotW = Math.max(40, width - margin.left - margin.right);
      const plotH = Math.max(40, height - margin.top - margin.bottom);
      // keep the map square-ish, centered
      const side = Math.min(plotW, plotH);
      const left = margin.left + (plotW - side) / 2;
      const top = margin.top + (plotH - side) / 2;
      const sx = side / GRID;
      const sy = side / GRID;

      // filled contour bands + isoline strokes
      const gen = contours().size([GRID, GRID]).thresholds(THRESHOLDS);
      const bands = gen(Array.from(field));
      ctx.save();
      ctx.beginPath();
      ctx.rect(left, top, side, side);
      ctx.clip();
      ctx.fillStyle = sentimentColor(THRESHOLDS[0]);
      ctx.fillRect(left, top, side, side);
      for (const band of bands) {
        ctx.beginPath();
        for (const poly of band.coordinates) {
          for (const ring of poly) {
            ring.forEach(([gx, gy], i) => {
              const x = left + gx * sx;
              const y = top + gy * sy;
              if (i === 0) ctx.moveTo(x, y);
              else ctx.lineTo(x, y);
            });
            ctx.closePath();
          }
        }
        ctx.fillStyle = sentimentColor(band.value);
        ctx.fill();
        ctx.strokeStyle = 'rgba(239, 232, 216, 0.25)';
        ctx.lineWidth = 1;
        ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = 'rgba(239, 232, 216, 0.3)';
      ctx.strokeRect(left, top, side, side);

      // markers
      const placed: Placed[] = [];
      const mapped = analysts.filter((a) => a.persona.terrain);
      const labelFont = `${small ? 10 : 11}px "Source Sans 3", sans-serif`;
      for (const a of mapped) {
        const t = a.persona.terrain!;
        // field sample i sits at grid coordinate i + 0.5 in d3-contour space
        const gx = (t.focus / 10) * (GRID - 1) + 0.5;
        const gy = (t.edge / 10) * (GRID - 1) + 0.5;
        const px = left + gx * sx;
        const py = top + gy * sy;
        const isSel = a.slug === selected;
        ctx.beginPath();
        ctx.arc(px, py, small ? 6 : 7, 0, Math.PI * 2);
        ctx.fillStyle = a.sentiment == null ? '#2f3228' : sentimentColor(a.sentiment);
        ctx.fill();
        ctx.lineWidth = isSel ? 2.4 : 1.1;
        ctx.strokeStyle = isSel ? '#efe8d8' : 'rgba(239, 232, 216, 0.45)';
        ctx.stroke();
        ctx.font = labelFont;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        ctx.fillStyle = '#c8c2b0';
        const label = a.persona.name.split(' ').slice(-1)[0];
        ctx.fillText(label, px, py + (small ? 9 : 11));
        placed.push({ slug: a.slug, label, px, py, stance: a.sentiment });
      }
      placedRef.current = placed;

      // axis labels
      ctx.fillStyle = '#c8c2b0';
      ctx.font = `${small ? 10 : 12}px "IBM Plex Mono", ui-monospace, monospace`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillText('← numbers · narrative →', left + side / 2, top + side + (small ? 8 : 12));
      ctx.save();
      ctx.translate(left - (small ? 8 : 12), top + side / 2);
      ctx.rotate(Math.PI / 2);
      ctx.textBaseline = 'bottom';
      ctx.fillText('← softball · grilling →', 0, 0);
      ctx.restore();
    };

    draw();
    const ro = new ResizeObserver(draw);
    ro.observe(wrap);

    const onClick = (ev: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      const x = ev.clientX - rect.left;
      const y = ev.clientY - rect.top;
      let best: Placed | null = null;
      let bestD = 24;
      for (const p of placedRef.current) {
        const d = Math.hypot(p.px - x, p.py - y);
        if (d < bestD) {
          bestD = d;
          best = p;
        }
      }
      onSelectRef.current(best?.slug ?? null);
    };
    canvas.addEventListener('click', onClick);
    return () => {
      ro.disconnect();
      canvas.removeEventListener('click', onClick);
    };
  }, [analysts, field, selected]);

  return (
    <div className="terrain-2d-wrap" ref={wrapRef}>
      <canvas ref={canvasRef} data-testid="terrain-2d" />
    </div>
  );
}
