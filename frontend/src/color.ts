export const NEUTRAL = 5;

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

export function sentimentRGB(s: number | null | undefined): [number, number, number] {
  if (s == null) return [58, 60, 52];
  const t = Math.max(0, Math.min(10, s)) / 10;
  const cold = [61, 107, 138];
  const warm = [227, 163, 76];
  const hot = [226, 76, 42];
  const from = t < 0.5 ? cold : warm;
  const to = t < 0.5 ? warm : hot;
  const u = t < 0.5 ? t * 2 : (t - 0.5) * 2;
  return [
    Math.round(from[0] + (to[0] - from[0]) * u),
    Math.round(from[1] + (to[1] - from[1]) * u),
    Math.round(from[2] + (to[2] - from[2]) * u),
  ];
}
