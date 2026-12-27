// The edit, as ../native/state.rs reads it, and what the page needs to know of its geometry.
export type Rect = { x: number; y: number; w: number; h: number };
export type Point = [number, number];
export type Rgb = [number, number, number];
export type Stroke = { marker: boolean; color: Rgb; width: number; points: Point[] };
export type Lamp = { x: number; y: number; color: Rgb; intensity: number; softness: number };

export type Edit = {
  original: boolean;
  erased: number[];
  flip: boolean;
  turn: number;
  angle: number;
  crop: Rect | null;
  auto: number;
  light: Record<LightKey, number>;
  color: Record<ColorKey, number>;
  lamps: Lamp[];
  dim: number;
  background: { kind: "keep" | "blur" | "remove" | "color"; blur: number; color: Rgb };
  filter: { name: string; amount: number };
  strokes: Stroke[];
};
export const LIGHT = ["brightness", "exposure", "contrast", "highlights", "shadows", "vignette"] as const;
export const COLOR = ["saturation", "warmth", "tint"] as const;
export type LightKey = (typeof LIGHT)[number];
export type ColorKey = (typeof COLOR)[number];

export const NEW: Edit = {
  original: false,
  erased: [],
  flip: false,
  turn: 0,
  angle: 0,
  crop: null,
  auto: 0,
  light: { brightness: 0, exposure: 0, contrast: 0, highlights: 0, shadows: 0, vignette: 0 },
  color: { saturation: 0, warmth: 0, tint: 0 },
  lamps: [],
  dim: 0,
  background: { kind: "keep", blur: 50, color: [255, 255, 255] },
  filter: { name: "", amount: 100 },
  strokes: [],
};

export type Info = {
  path: string;
  name: string;
  width: number;
  height: number;
  original: [number, number] | null;
  kept: boolean;
  format: string;
  writable: boolean;
};

export const same = (a: Edit, b: Edit) => JSON.stringify(a) === JSON.stringify(b);

/** The size of the picture once it is turned. */
export function frame(info: Info, edit: Edit) {
  const [w, h] = edit.original && info.original ? info.original : [info.width, info.height];
  return edit.turn % 2 ? { w: h, h: w } : { w, h };
}

/** The same rounding as `crop` in ../native/look.rs. */
export function cropped(info: Info, edit: Edit): Rect {
  const { w, h } = frame(info, edit);
  const c = edit.crop ?? { x: 0, y: 0, w: 1, h: 1 };
  const x = Math.min(Math.round(c.x * w), w - 1);
  const y = Math.min(Math.round(c.y * h), h - 1);
  return { x, y, w: clamp(Math.round(c.w * w), 1, w - x), h: clamp(Math.round(c.h * h), 1, h - y) };
}

export const clamp = (v: number, low: number, high: number) => Math.min(Math.max(v, low), high);

const whole = (c: Rect | null) => c ?? { x: 0, y: 0, w: 1, h: 1 };
const tidy = (c: Rect) => (c.w > 0.9999 && c.h > 0.9999 ? null : c);

export function rotate(edit: Edit, by: 1 | -1): Edit {
  const c = whole(edit.crop);
  const crop = by === 1 ? { x: 1 - c.y - c.h, y: c.x, w: c.h, h: c.w } : { x: c.y, y: 1 - c.x - c.w, w: c.h, h: c.w };
  return { ...edit, turn: (edit.turn + by + 4) % 4, crop: tidy(crop) };
}

/** Of what is seen, turned as it is: the file is flipped first and turned after. */
export function mirror(edit: Edit, upsideDown: boolean): Edit {
  const c = whole(edit.crop);
  const crop = upsideDown ? { ...c, y: 1 - c.y - c.h } : { ...c, x: 1 - c.x - c.w };
  const turn = (4 - edit.turn + (upsideDown ? 2 : 0)) % 4;
  return { ...edit, flip: !edit.flip, turn, angle: -edit.angle || 0, crop: tidy(crop) };
}

/** The biggest crop of that shape inside the one there is, or inside the picture. */
export function shape(info: Info, edit: Edit, ratio: number): Edit {
  const f = frame(info, edit);
  const c = whole(edit.crop);
  const middle = { x: (c.x + c.w / 2) * f.w, y: (c.y + c.h / 2) * f.h };
  const w = Math.min(f.w, f.h * ratio);
  const h = w / ratio;
  const x = clamp(middle.x - w / 2, 0, f.w - w);
  const y = clamp(middle.y - h / 2, 0, f.h - h);
  return { ...edit, crop: tidy({ x: x / f.w, y: y / f.h, w: w / f.w, h: h / f.h }) };
}

/** A crop dragged by `side` ("n", "se"… or "" for all of it) by `dx` and `dy`, in fractions. */
export function drag(from: Rect, side: string, dx: number, dy: number, size: { w: number; h: number }, ratio: number | null): Rect {
  if (!side) return { ...from, x: clamp(from.x + dx, 0, 1 - from.w), y: clamp(from.y + dy, 0, 1 - from.h) };
  const least = { w: Math.min(1, 16 / size.w), h: Math.min(1, 16 / size.h) };
  let left = from.x;
  let top = from.y;
  let right = from.x + from.w;
  let low = from.y + from.h;
  if (side.includes("w")) left = clamp(left + dx, 0, right - least.w);
  if (side.includes("e")) right = clamp(right + dx, left + least.w, 1);
  if (side.includes("n")) top = clamp(top + dy, 0, low - least.h);
  if (side.includes("s")) low = clamp(low + dy, top + least.h, 1);
  if (!ratio) return { x: left, y: top, w: right - left, h: low - top };
  // The corner across stays; an edge grows from its middle.
  const r = (ratio * size.h) / size.w;
  const room = {
    w: side.includes("w") ? from.x + from.w : side.includes("e") ? 1 - from.x : 2 * Math.min(from.x + from.w / 2, 1 - from.x - from.w / 2),
    h: side.includes("n") ? from.y + from.h : side.includes("s") ? 1 - from.y : 2 * Math.min(from.y + from.h / 2, 1 - from.y - from.h / 2),
  };
  let w = side === "n" || side === "s" ? (low - top) * r : right - left;
  if (side.length === 2) w = Math.max(w, (low - top) * r);
  w = clamp(w, Math.max(least.w, least.h * r), Math.min(room.w, room.h * r));
  const h = w / r;
  const x = side.includes("w") ? from.x + from.w - w : side.includes("e") ? from.x : from.x + (from.w - w) / 2;
  const y = side.includes("n") ? from.y + from.h - h : side.includes("s") ? from.y : from.y + (from.h - h) / 2;
  return { x: clamp(x, 0, 1 - w), y: clamp(y, 0, 1 - h), w, h };
}

/** [a, b, c, d, e, f], as in ../native/look.rs. */
export type Matrix = [number, number, number, number, number, number];
export const apply = ([a, b, c, d, e, f]: Matrix, x: number, y: number): Point => [a * x + c * y + e, b * x + d * y + f];
export function inverse([a, b, c, d, e, f]: Matrix): Matrix {
  const k = 1 / (a * d - b * c);
  return [d * k, -b * k, -c * k, a * k, (c * f - d * e) * k, (b * e - a * f) * k];
}
export const scale = ([a, b, c, d]: Matrix) => Math.sqrt(Math.abs(a * d - b * c));
