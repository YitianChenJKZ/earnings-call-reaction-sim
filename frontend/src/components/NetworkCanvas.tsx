import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation } from 'd3';
import { useEffect, useRef } from 'react';
import type { AnalystResult } from '../types';

export function sentimentColor(s: number | null | undefined): string {
  if (s == null) return '#3a3c34';
  const t = Math.max(0, Math.min(10, s)) / 10;
  // cold steel → warm amber → vermillion
  const cold = [61, 107, 138];
  const warm = [227, 163, 76];
  const hot = [226, 76, 42];
  const from = t < 0.5 ? cold : warm;
  const to = t < 0.5 ? warm : hot;
  const u = t < 0.5 ? t * 2 : (t - 0.5) * 2;
  const rgb = from.map((c, i) => Math.round(c + (to[i] - c) * u));
  return `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})`;
}

interface SimNode {
  id: string;
  kind: 'company' | 'analyst';
  slug?: string;
  label: string;
  sentiment: number | null;
  informed: boolean;
  x: number;
  y: number;
  vx?: number;
  vy?: number;
  r: number;
}

interface Props {
  ticker: string;
  analysts: AnalystResult[];
  selected: string | null;
  onSelect: (slug: string | null) => void;
  pulse: boolean;
}

export function NetworkCanvas({ ticker, analysts, selected, onSelect, pulse }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const nodesRef = useRef<SimNode[]>([]);
  const selectedRef = useRef(selected);
  const pulseRef = useRef(pulse);
  const transformRef = useRef({ s: 1, tx: 0, ty: 0 });
  selectedRef.current = selected;
  pulseRef.current = pulse;

  useEffect(() => {
    const company: SimNode = {
      id: 'company',
      kind: 'company',
      label: ticker,
      sentiment: null,
      informed: true,
      x: 0,
      y: 0,
      r: 18,
    };
    const nodes: SimNode[] = [
      company,
      ...analysts.map((a, i) => {
        const angle = (i / Math.max(1, analysts.length)) * Math.PI * 2 - Math.PI / 2;
        return {
          id: a.slug,
          kind: 'analyst' as const,
          slug: a.slug,
          label: a.persona.name.split(' ').slice(-1)[0],
          sentiment: a.sentiment,
          informed: Boolean(a.questions?.length) || Boolean(a.error),
          x: Math.cos(angle) * 180,
          y: Math.sin(angle) * 180,
          r: 9,
        };
      }),
    ];
    nodesRef.current = nodes;
    const links = analysts.map((a) => ({ source: 'company', target: a.slug }));
    const sim = forceSimulation(nodes)
      .force('charge', forceManyBody().strength(-80))
      .force('center', forceCenter(0, 0))
      .force('collide', forceCollide<SimNode>().radius((d) => d.r + 10))
      .force(
        'link',
        forceLink(links)
          .id((d) => (d as SimNode).id)
          .distance(170)
          .strength(0.6),
      )
      .stop();
    for (let i = 0; i < 80; i++) sim.tick();
    return () => {
      sim.stop();
    };
  }, [ticker, analysts.length]);

  useEffect(() => {
    const map = new Map(analysts.map((a) => [a.slug, a]));
    for (const n of nodesRef.current) {
      if (n.kind === 'analyst' && n.slug) {
        const a = map.get(n.slug);
        if (!a) continue;
        n.sentiment = a.sentiment;
        n.informed = Boolean(a.questions?.length) || Boolean(a.error);
      }
    }
  }, [analysts]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrap = wrapRef.current;
    if (!canvas || !wrap) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const fit = () => {
      const dpr = window.devicePixelRatio || 1;
      const width = wrap.clientWidth;
      const height = wrap.clientHeight;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const nodes = nodesRef.current;
      let minX = Infinity,
        maxX = -Infinity,
        minY = Infinity,
        maxY = -Infinity;
      for (const n of nodes) {
        minX = Math.min(minX, n.x);
        maxX = Math.max(maxX, n.x);
        minY = Math.min(minY, n.y);
        maxY = Math.max(maxY, n.y);
      }
      const pad = 48;
      const s = Math.min((width - pad * 2) / Math.max(40, maxX - minX), (height - pad * 2) / Math.max(40, maxY - minY));
      transformRef.current = {
        s,
        tx: (width - (maxX + minX) * s) / 2,
        ty: (height - (maxY + minY) * s) / 2,
      };
    };

    const draw = (now: number) => {
      const width = wrap.clientWidth;
      const height = wrap.clientHeight;
      ctx.clearRect(0, 0, width, height);
      const { s, tx, ty } = transformRef.current;
      const pulseT = pulseRef.current ? 0.55 + 0.45 * Math.sin(now / 180) : 1;
      const nodes = nodesRef.current;
      const company = nodes.find((n) => n.kind === 'company');
      if (company) {
        for (const n of nodes) {
          if (n.kind !== 'analyst') continue;
          ctx.beginPath();
          ctx.moveTo(company.x * s + tx, company.y * s + ty);
          ctx.lineTo(n.x * s + tx, n.y * s + ty);
          ctx.strokeStyle = n.informed ? 'rgba(239,232,216,0.16)' : 'rgba(239,232,216,0.05)';
          ctx.lineWidth = n.informed ? 1.1 : 0.6;
          ctx.stroke();
        }
      }
      for (const n of nodes) {
        const x = n.x * s + tx;
        const y = n.y * s + ty;
        const r = n.kind === 'company' ? 16 : n.informed ? 9 + 1.4 * pulseT : 8;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        if (n.kind === 'company') {
          ctx.fillStyle = '#efe8d8';
        } else {
          ctx.fillStyle = n.informed ? sentimentColor(n.sentiment) : '#2f3228';
        }
        ctx.fill();
        const isSel = n.slug && n.slug === selectedRef.current;
        ctx.lineWidth = isSel ? 2.4 : 1.1;
        ctx.strokeStyle = isSel ? '#efe8d8' : 'rgba(239,232,216,0.35)';
        ctx.stroke();
        ctx.fillStyle = n.kind === 'company' ? '#0c0d0b' : '#efe8d8';
        ctx.font = n.kind === 'company' ? '600 11px "IBM Plex Mono", monospace' : '11px "Source Sans 3", sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        ctx.fillStyle = n.kind === 'company' ? '#0c0d0b' : '#c8c2b0';
        if (n.kind === 'company') {
          ctx.fillStyle = '#0c0d0b';
          ctx.textBaseline = 'middle';
          ctx.fillText(n.label, x, y);
        } else {
          ctx.fillText(n.label, x, y + r + 4);
        }
      }
    };

    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(wrap);
    let raf = 0;
    const loop = (now: number) => {
      draw(now);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);

    const onClick = (ev: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      const { s, tx, ty } = transformRef.current;
      const wx = (ev.clientX - rect.left - tx) / s;
      const wy = (ev.clientY - rect.top - ty) / s;
      let best: SimNode | null = null;
      let bestD = 36 / s;
      for (const n of nodesRef.current) {
        if (n.kind !== 'analyst' || !n.slug) continue;
        const d = Math.hypot(n.x - wx, n.y - wy);
        if (d < bestD) {
          bestD = d;
          best = n;
        }
      }
      onSelect(best?.slug ?? null);
    };
    canvas.addEventListener('click', onClick);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      canvas.removeEventListener('click', onClick);
    };
  }, [onSelect, ticker, analysts.length]);

  return (
    <div className="canvas-stage" ref={wrapRef}>
      <canvas ref={canvasRef} data-testid="network-canvas" />
      <div className="legend">
        <div className="legend-row">
          <span>
            <i className="swatch" style={{ background: '#3d6b8a' }} />
            cold 0
          </span>
          <span>
            <i className="swatch" style={{ background: '#e3a34c' }} />
            mixed
          </span>
          <span>
            <i className="swatch" style={{ background: '#e24c2a' }} />
            hot 10
          </span>
        </div>
        <div className="legend-row">fill = sentiment toward the print</div>
      </div>
    </div>
  );
}
