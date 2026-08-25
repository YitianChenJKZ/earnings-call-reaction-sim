import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from 'react';
import type { AnalystResult } from '../types';
import { buildField } from '../terrain/field';
import type { TerrainPoint } from '../terrain/field';
import { TerrainMap2D } from './TerrainMap2D';

type TerrainViewComponent = typeof import('./TerrainView').default;

// a failed chunk load (flaky network, redeployed hashed assets) routes to the
// same 2-D fallback as a WebGL failure instead of crashing the app
function ChunkLoadFailed({ onWebGLFail }: { onWebGLFail: () => void }) {
  useEffect(() => {
    onWebGLFail();
  }, [onWebGLFail]);
  return null;
}

const TerrainView = lazy(() =>
  import('./TerrainView').catch(() => ({
    default: ChunkLoadFailed as unknown as TerrainViewComponent,
  })),
);

interface Props {
  analysts: AnalystResult[];
  selected: string | null;
  onSelect: (slug: string | null) => void;
  onSnapshot?: (fn: () => string | null) => void;
}

export function TerrainStage({ analysts, selected, onSelect, onSnapshot }: Props) {
  const [view, setView] = useState<'3d' | '2d'>('3d');
  const [webglFailed, setWebglFailed] = useState(false);

  const points = useMemo<TerrainPoint[]>(
    () =>
      analysts
        .filter((a) => a.persona.terrain)
        .map((a) => ({
          slug: a.slug,
          x: a.persona.terrain!.focus,
          z: a.persona.terrain!.edge,
          stance: a.sentiment,
        })),
    [analysts],
  );
  const field = useMemo(() => buildField(points), [points]);

  const onWebGLFail = useCallback(() => {
    setWebglFailed(true);
    setView('2d');
  }, []);

  const show2d = view === '2d' || webglFailed;

  return (
    <div className="canvas-stage terrain-stage" data-testid="terrain-stage">
      {show2d ? (
        <TerrainMap2D analysts={analysts} field={field} selected={selected} onSelect={onSelect} />
      ) : (
        <Suspense fallback={<div className="terrain-loading">shaping terrain…</div>}>
          <TerrainView
            analysts={analysts}
            field={field}
            selected={selected}
            onSelect={onSelect}
            onSnapshot={onSnapshot}
            onWebGLFail={onWebGLFail}
          />
        </Suspense>
      )}
      {!webglFailed && (
        <button
          type="button"
          className="view-toggle"
          data-testid="view-toggle"
          onClick={() => setView((v) => (v === '3d' ? '2d' : '3d'))}
        >
          {show2d ? '3-D view' : 'map view'}
        </button>
      )}
      <div className="legend terrain-legend">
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
        <div className="legend-row">height &amp; color = stance on this call</div>
        <div className="legend-row terrain-caption">
          positions derived from each analyst&apos;s public questioning history.
        </div>
        {analysts.length > 0 && points.length === 0 && (
          <div className="legend-row terrain-note">no terrain positions for this roster</div>
        )}
      </div>
    </div>
  );
}
