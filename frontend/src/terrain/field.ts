// Pure scalar-field math shared by the 3-D and 2-D terrain renderers.
// No three.js imports here.

export const GRID = 96;

/**
 * Gaussian kernel width in trait units (axes run 0-10). Tuned so a roster of
 * 4-8 analysts reads as rolling terrain rather than isolated spikes or mush.
 */
export const SIGMA = 1.6;

/** Neutral pull so empty regions decay to flat sea level (stance 5). */
export const NEUTRAL_WEIGHT = 0.06;

export const SEA_LEVEL = 5;

export interface TerrainPoint {
  slug: string;
  /** focus trait, 0 numbers - 10 narrative */
  x: number;
  /** edge trait, 0 softball - 10 grilling */
  z: number;
  stance: number | null;
}

/**
 * Build a grid x grid scalar field (stance units 0-10), sampled at the lattice
 * points i / (grid - 1) * 10 so index j * grid + i corresponds one-to-one with
 * the vertices of a plane with (grid - 1) segments per side.
 *
 * Gaussian inverse-distance weighting: for sample point c,
 *   w_i = exp(-d(c, p_i)^2 / (2 * SIGMA^2))   over points with stance != null
 *   field(c) = (sum w_i * stance_i + w0 * 5) / (sum w_i + w0)
 */
export function buildField(points: TerrainPoint[], grid = GRID): Float32Array {
  const field = new Float32Array(grid * grid);
  const active = points.filter((p) => p.stance != null);
  if (!active.length) {
    field.fill(SEA_LEVEL);
    return field;
  }
  const inv = 1 / (2 * SIGMA * SIGMA);
  const step = 10 / (grid - 1);
  for (let j = 0; j < grid; j++) {
    const cz = j * step;
    for (let i = 0; i < grid; i++) {
      const cx = i * step;
      let num = NEUTRAL_WEIGHT * SEA_LEVEL;
      let den = NEUTRAL_WEIGHT;
      for (const p of active) {
        const dx = cx - p.x;
        const dz = cz - p.z;
        const w = Math.exp(-(dx * dx + dz * dz) * inv);
        num += w * (p.stance as number);
        den += w;
      }
      field[j * grid + i] = num / den;
    }
  }
  return field;
}

export function fieldMinMax(field: Float32Array): [number, number] {
  let min = Infinity;
  let max = -Infinity;
  for (let i = 0; i < field.length; i++) {
    const v = field[i];
    if (v < min) min = v;
    if (v > max) max = v;
  }
  if (!field.length) return [SEA_LEVEL, SEA_LEVEL];
  return [min, max];
}

/**
 * Bilinear sample of the field at trait coordinates (x, z), both 0-10.
 * Used by both renderers to sit markers on the surface.
 */
export function sampleField(field: Float32Array, x: number, z: number, grid = GRID): number {
  const gx = Math.max(0, Math.min(grid - 1, (x / 10) * (grid - 1)));
  const gz = Math.max(0, Math.min(grid - 1, (z / 10) * (grid - 1)));
  const i0 = Math.floor(gx);
  const j0 = Math.floor(gz);
  const i1 = Math.min(grid - 1, i0 + 1);
  const j1 = Math.min(grid - 1, j0 + 1);
  const fx = gx - i0;
  const fz = gz - j0;
  const a = field[j0 * grid + i0];
  const b = field[j0 * grid + i1];
  const c = field[j1 * grid + i0];
  const d = field[j1 * grid + i1];
  return (a * (1 - fx) + b * fx) * (1 - fz) + (c * (1 - fx) + d * fx) * fz;
}
