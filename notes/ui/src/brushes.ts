// How each drawing tool looks: its icon and the mark it leaves. A stroke painted again is the same
// stroke, to the pixel, so that undo and redo never change what was drawn.
export const tools = {
  Pen: '<path d="M8 22V11l4-9 4 9v11"/><path d="M10 6.500 12 2l2 4.500Z" fill="currentColor"/><path d="M8 15h8"/>',
  Monoline: '<path d="M9 22V10l1.500-3h3L15 10v12"/><circle cx="12" cy="4.500" r="2.300" fill="currentColor"/>',
  Marker: '<path d="M7 22v-10h10v10M9 12V7h6v5"/><path d="M9.500 7V4l5-2.500V7Z" fill="currentColor"/>',
  Pencil: '<path d="M8 22V10l4-8 4 8v12M8 10l2 1.500 2-1.500 2 1.500 2-1.500M12 12v10"/><path d="M10.700 4.600 12 2l1.300 2.600Z" fill="currentColor"/>',
  Crayon: '<path d="M8 22V9h8v13M8 9l2.500-6q1.500-1.500 3 0L16 9Z" fill="currentColor"/><path d="M8 13h8M8 18h8" stroke="var(--raise)"/>',
  "Fountain Pen": '<path d="M9 22v-7L6.500 10 12 2l5.500 8-2.500 5v7M9 15h6M12 3v7"/><circle cx="12" cy="11.500" r="1.400" fill="currentColor"/>',
  Reed: '<path d="M8 22V3l8 4v15M8 12h8M8 17h8"/><path d="M8 3l8 4v2L8 5Z" fill="currentColor"/>',
  Watercolor: '<path d="M12 1.500c5 6 4.500 8.500 2.500 11.500h-5C7.500 10 7 7.500 12 1.500Z" fill="currentColor"/><path d="M9.500 13h5v3h-5zM10.500 16l-.5 6h4l-.5-6"/>',
  Eraser: '<path d="M7 22V6q0-3 3-3h4q3 0 3 3v16M7 11h10M7 15h10"/>',
};

export type Point = { x: number; y: number; pressure: number };
export type Stroke = { tool: keyof typeof tools; color: string; width: number; seed: number; points: Point[] };

/** The same numbers for the same seed (mulberry32). */
function random(seed: number) {
  return () => {
    let t = (seed += 0x6d2b79f5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function path(ctx: CanvasRenderingContext2D, points: Point[], width: number) {
  ctx.lineWidth = width;
  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  for (const p of points) ctx.lineTo(p.x, p.y);
  ctx.stroke();
}

let wash: HTMLCanvasElement | undefined;

export function paint(ctx: CanvasRenderingContext2D, stroke: Stroke) {
  const { tool, color, width, seed } = stroke;
  const first = stroke.points[0];
  // A click leaves a dot.
  const points = stroke.points.length > 1 ? stroke.points : [first, { ...first, x: first.x + 0.5 }];
  const segments = points.slice(1).map((to, index) => [points[index], to] as const);
  ctx.save();
  ctx.strokeStyle = ctx.fillStyle = tool === "Eraser" ? "#fff" : color;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (tool === "Monoline") path(ctx, points, width);
  else if (tool === "Eraser") path(ctx, points, width * 8);
  else if (tool === "Marker") {
    ctx.globalAlpha = 0.35;
    ctx.lineCap = "square";
    path(ctx, points, width * 5);
  } else if (tool === "Pencil") {
    ctx.globalAlpha = 0.68;
    path(ctx, points, width * 0.55);
  } else if (tool === "Pen") {
    // Fuller than Monoline, follows the pressure and tapers at both ends, also with a mouse.
    segments.forEach(([from, to], index) => {
      const taper = Math.min(1, (index + 1) / 7, (segments.length - index) / 7);
      path(ctx, [from, to], width * (0.7 + to.pressure * 1.8) * (0.25 + taper * 0.75));
    });
  } else if (tool === "Fountain Pen") {
    // Thick across the nib and when slow, thin along it and when fast.
    let thick = width;
    for (const [from, to] of segments) {
      const across = Math.abs(Math.sin(Math.atan2(to.y - from.y, to.x - from.x) + Math.PI / 4));
      const slow = 1 / (1 + Math.hypot(to.x - from.x, to.y - from.y) / 60);
      thick = thick * 0.6 + width * (0.25 + across * 2.4) * (0.5 + slow * 0.7) * 0.4;
      path(ctx, [from, to], thick);
    }
  } else if (tool === "Reed") {
    // A flat nib held at 45 degrees: each step fills what its edge sweeps.
    const nib = (width * 2 + 3) * Math.SQRT1_2;
    ctx.lineWidth = 1.5;
    for (const [from, to] of segments) {
      ctx.beginPath();
      ctx.moveTo(from.x - nib, from.y + nib);
      ctx.lineTo(from.x + nib, from.y - nib);
      ctx.lineTo(to.x + nib, to.y - nib);
      ctx.lineTo(to.x - nib, to.y + nib);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  } else if (tool === "Crayon") {
    // Wax catches on the grain of the paper: specks, with gaps between them.
    const next = random(seed);
    const radius = width * 1.3 + 3;
    ctx.globalAlpha = 0.8;
    for (const [from, to] of segments) {
      const steps = Math.max(1, Math.ceil(Math.hypot(to.x - from.x, to.y - from.y) / 2));
      for (let step = 0; step < steps; step++) {
        const x = from.x + ((to.x - from.x) * step) / steps;
        const y = from.y + ((to.y - from.y) * step) / steps;
        for (let speck = 0; speck < radius * 0.9; speck++) {
          const angle = next() * Math.PI * 2;
          const far = Math.sqrt(next()) * radius;
          const size = 1 + next() * 1.6;
          ctx.fillRect(x + Math.cos(angle) * far, y + Math.sin(angle) * far, size, size);
        }
      }
    }
  } else {
    // Watercolour: a pale wash with the pigment gathered at its edge; washes over each other add up.
    wash ??= document.createElement("canvas");
    wash.width = ctx.canvas.width;
    wash.height = ctx.canvas.height;
    const water = wash.getContext("2d")!;
    const wide = width * 5 + 8;
    water.strokeStyle = color;
    water.lineCap = water.lineJoin = "round";
    path(water, points, wide);
    water.globalCompositeOperation = "destination-out";
    water.globalAlpha = 0.3;
    path(water, points, wide - 5);
    water.globalAlpha = 0.25;
    path(water, points, wide * 0.6);
    ctx.globalCompositeOperation = "multiply";
    ctx.globalAlpha = 0.5;
    ctx.drawImage(wash, 0, 0);
  }
  ctx.restore();
}
