/**
 * Colours for the wall-thickness map.
 *
 * Read against the chosen process's minimum wall, which is what makes a
 * thickness good or bad: red at or below the limit, through amber, to blue
 * for comfortably thick walls. Grey where no opposite wall was found.
 *
 * The top of the scale is capped near the part's typical wall. Otherwise the
 * long edge faces - which measure along the part's length - would set the
 * scale and squeeze every real wall into the same colour.
 */

export interface ThicknessScale {
  /** At or below this, walls are red. */
  limit: number;
  /** At or above this, walls are blue. */
  top: number;
  /** Whether `limit` is the process's minimum wall, or only a reference point. */
  fromProcess: boolean;
}

const RED = [0.86, 0.2, 0.17];
const AMBER = [0.95, 0.66, 0.15];
const GREEN = [0.36, 0.72, 0.42];
const BLUE = [0.23, 0.48, 0.86];
const GREY = [0.55, 0.55, 0.55];

export function scaleFor(limit: number | null, median: number | null): ThicknessScale {
  const fromProcess = Boolean(limit && limit > 0);
  const floor = fromProcess ? (limit as number) : Math.max((median ?? 1) * 0.5, 0.1);
  return { limit: floor, top: Math.max(floor * 4, (median ?? floor) * 1.5), fromProcess };
}

export function colourFor(thickness: number | null, scale: ThicknessScale): number[] {
  if (thickness == null || !Number.isFinite(thickness)) return GREY;
  if (thickness <= scale.limit) return RED;
  const t = Math.min(1, (thickness - scale.limit) / (scale.top - scale.limit));
  // Three bands: amber just above the limit, green in the comfortable middle,
  // blue for thick walls.
  if (t < 0.33) return mix(AMBER, GREEN, t / 0.33);
  return mix(GREEN, BLUE, (t - 0.33) / 0.67);
}

/** One RGB triple per vertex: each triangle's three corners share its colour. */
export function triangleColours(values: (number | null)[], scale: ThicknessScale): Float32Array {
  const colours = new Float32Array(values.length * 9);
  values.forEach((value, i) => {
    const [r, g, b] = colourFor(value, scale);
    for (let corner = 0; corner < 3; corner += 1) colours.set([r, g, b], i * 9 + corner * 3);
  });
  return colours;
}

export const LEGEND_STOPS = (scale: ThicknessScale) => {
  const mid = scale.limit + (scale.top - scale.limit) * 0.33;
  return [
    { short: `<= ${fmt(scale.limit)}`, colour: RED },
    { short: `${fmt(scale.limit)}-${fmt(mid)}`, colour: AMBER },
    { short: `${fmt(mid)}-${fmt(scale.top)}`, colour: GREEN },
    { short: `>= ${fmt(scale.top)}`, colour: BLUE },
  ];
};

export const rgb = ([r, g, b]: number[]) =>
  `rgb(${Math.round(r * 255)}, ${Math.round(g * 255)}, ${Math.round(b * 255)})`;

function mix(a: number[], b: number[], t: number): number[] {
  const k = Math.max(0, Math.min(1, t));
  return a.map((v, i) => v + (b[i] - v) * k);
}

function fmt(value: number): string {
  return value >= 10 ? value.toFixed(0) : value.toFixed(1);
}
