// The picture, what is drawn over it and its zoom. Rust draws only the part that is seen, at the size it is seen.
import { type PointerEvent as Press, type ReactNode, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { pixels } from "./bridge";
import { apply, clamp, cropped, drag, type Edit, frame, type Info, inverse, type Lamp, type Matrix, type Point, type Rect, type Rgb, scale, type Stroke } from "./edit";
import { t } from "./i18n";

export type Tool =
  | { kind: "pan" }
  | { kind: "crop"; ratio: number | null }
  | { kind: "draw"; marker: boolean; color: Rgb; width: number }
  | { kind: "rub" }
  | { kind: "erase"; width: number }
  | { kind: "lamps"; picked: number };

/** Screen pixels of one pixel of the picture; null is what fits. */
export type Zoom = number | null;
export const ZOOMS = [0.1, 0.25, 0.5, 1, 2, 4, 8];

type Shown = { view: Rect; matrix: Matrix; out: { w: number; h: number }; geometry: string; scale: number; middle: Point };

const MARGIN = 28;
const SIDES = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
const geometry = (edit: Edit, whole: boolean) => JSON.stringify([edit.original, edit.flip, edit.turn, edit.angle, whole || edit.crop]);

export function Stage(props: {
  info: Info;
  edit: Edit;
  tool: Tool;
  busy: string;
  zoom: Zoom;
  onZoom(zoom: Zoom): void;
  onScale(scale: number): void;
  live(edit: Edit): void;
  done(): void;
  /** False if nothing was removed. */
  onErase(stroke: Stroke): Promise<boolean>;
  onLamp(index: number): void;
  onError(error: Error): void;
  children?: ReactNode;
}) {
  const { info, edit, tool, zoom } = props;
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0, dpr: 1 });
  const [shown, setShown] = useState<Shown | null>(null);
  const [middle, setMiddle] = useState<Point | null>(null);
  const [line, setLine] = useState<Point[] | null>(null);
  const [cursor, setCursor] = useState<Point | null>(null);
  const held = useRef<((e: PointerEvent) => void) | null>(null);
  const latest = useRef(props);
  latest.current = props;

  useLayoutEffect(() => {
    const measure = () => setSize({ w: box.current!.clientWidth, h: box.current!.clientHeight, dpr: devicePixelRatio });
    const watch = new ResizeObserver(measure);
    watch.observe(box.current!);
    measure();
    return () => watch.disconnect();
  }, []);

  const whole = tool.kind === "crop";
  const full = frame(info, edit);
  const region: Rect = whole ? { x: 0, y: 0, ...full } : cropped(info, edit);
  const fit = Math.min((size.w - 2 * MARGIN) / region.w, (size.h - 2 * MARGIN) / region.h, 1 / size.dpr);
  const css = Math.max(zoom === null ? fit : zoom / size.dpr, 0.001);
  // It moves only on the side where it does not fit.
  const hold = (at: number, start: number, length: number, room: number) => {
    const half = (room / 2 - MARGIN) / css;
    return length <= 2 * half ? start + length / 2 : clamp(at, start + half, start + length - half);
  };
  const [mx, my] = middle ?? [region.x + region.w / 2, region.y + region.h / 2];
  const center: Point = [hold(mx, region.x, region.w, size.w), hold(my, region.y, region.h, size.h)];
  const place = (r: Rect, k = css, c = center) => ({
    left: size.w / 2 + (r.x - c[0]) * k,
    top: size.h / 2 + (r.y - c[1]) * k,
    width: r.w * k,
    height: r.h * k,
  });

  const key = geometry(edit, whole);
  useEffect(() => setMiddle(null), [key]);
  useEffect(() => props.onScale(css * size.dpr), [css, size.dpr]);

  // ---------------------------------------------------------------- frames: one at a time, and the last one wins
  const wanted = useRef<{ edit: Edit; view: Rect; out: { w: number; h: number }; fine: boolean; shown: Omit<Shown, "matrix"> } | null>(null);
  const working = useRef(false);
  const pump = useCallback(async () => {
    if (working.current) return;
    working.current = true;
    while (wanted.current) {
      const ask = wanted.current;
      wanted.current = null;
      try {
        const { answer, data } = await pixels("frame", { state: ask.edit, view: ask.view, width: ask.out.w, height: ask.out.h, fine: ask.fine });
        const on = canvas.current;
        if (!on) break;
        on.width = answer.width;
        on.height = answer.height;
        on.getContext("2d")!.putImageData(new ImageData(data, answer.width, answer.height), 0, 0);
        on.dataset.fine = String(ask.fine);
        setShown({ ...ask.shown, matrix: answer.matrix });
        if (!held.current) setLine(null);
      } catch (error) {
        latest.current.onError(error as Error);
      }
    }
    working.current = false;
  }, []);

  const left = Math.max(region.x, center[0] - size.w / 2 / css);
  const top = Math.max(region.y, center[1] - size.h / 2 / css);
  const view: Rect = {
    x: left,
    y: top,
    w: Math.min(region.x + region.w, center[0] + size.w / 2 / css) - left,
    h: Math.min(region.y + region.h, center[1] + size.h / 2 / css) - top,
  };
  const asked = JSON.stringify([view, css, size.dpr, info.path]);
  useEffect(() => {
    if (!size.w || view.w <= 0 || view.h <= 0) return;
    const ask = (quick: boolean) => {
      const sharp = css * size.dpr;
      const small = quick ? Math.min(1, Math.sqrt(700_000 / (view.w * view.h * sharp * sharp))) : 1;
      const out = { w: Math.max(1, Math.round(view.w * sharp * small)), h: Math.max(1, Math.round(view.h * sharp * small)) };
      wanted.current = { edit, view, out, fine: !quick, shown: { view, out, geometry: key, scale: css, middle: center } };
      void pump();
    };
    ask(true);
    const rest = setTimeout(() => ask(false), 120);
    return () => clearTimeout(rest);
  }, [edit, asked, key, info]);

  // ------------------------------------------------------------------------------------------ pointer
  const at = (e: { clientX: number; clientY: number }): Point => {
    const r = box.current!.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  };
  const seen = shown && (shown.geometry === key ? place(shown.view) : place(shown.view, shown.scale, shown.middle));
  /** From the stage to the file, through what is on the canvas. */
  const toFile: Matrix | null = (() => {
    if (!shown || !seen) return null;
    const [a, b, c, d, e, f] = shown.matrix;
    const kx = shown.out.w / seen.width;
    const ky = shown.out.h / seen.height;
    return [a * kx, b * kx, c * ky, d * ky, e - (a * kx * seen.left + c * ky * seen.top), f - (b * kx * seen.left + d * ky * seen.top)];
  })();
  const toStage = toFile && inverse(toFile);
  const file = edit.original && info.original ? info.original : [info.width, info.height];
  const brush = "width" in tool && toFile ? tool.width / scale(toFile) : 0;

  const follow = (e: Press, move: (e: PointerEvent) => void, end?: () => void) => {
    e.preventDefault();
    e.stopPropagation();
    const target = e.currentTarget as HTMLElement;
    target.setPointerCapture(e.pointerId);
    held.current = move;
    const stop = () => {
      held.current = null;
      target.removeEventListener("pointermove", move);
      target.removeEventListener("pointerup", stop);
      target.removeEventListener("pointercancel", stop);
      end?.();
    };
    target.addEventListener("pointermove", move);
    target.addEventListener("pointerup", stop);
    target.addEventListener("pointercancel", stop);
  };

  const pan = (e: Press) => {
    const [x, y] = at(e);
    follow(e, (now) => {
      const [nx, ny] = at(now);
      setMiddle([center[0] - (nx - x) / css, center[1] - (ny - y) / css]);
    });
  };

  const press = (e: Press) => {
    if (props.busy) return;
    if (e.button === 1 || (e.button === 0 && (tool.kind === "pan" || tool.kind === "crop" || tool.kind === "lamps"))) return pan(e);
    if (e.button !== 0 || !toFile) return;
    if (tool.kind === "rub") {
      let strokes = edit.strokes;
      const rub = (now: { clientX: number; clientY: number }) => {
        const p = apply(toFile, ...at(now));
        const near = 8 * scale(toFile);
        const left = strokes.filter((stroke) => !touches(stroke, p, near));
        if (left.length !== strokes.length) {
          strokes = left;
          latest.current.live({ ...latest.current.edit, strokes });
        }
      };
      rub(e);
      return follow(e, rub, () => latest.current.done());
    }
    const points: Point[] = [at(e)];
    setLine([...points]);
    follow(
      e,
      (now) => {
        for (const step of now.getCoalescedEvents?.() ?? [now]) {
          const p = at(step);
          const last = points[points.length - 1];
          if (Math.hypot(p[0] - last[0], p[1] - last[1]) >= 1.5) points.push(p);
        }
        setLine([...points]);
        setCursor(at(now));
      },
      () => {
        const made = points.map((p) => apply(toFile, ...p));
        if (tool.kind === "erase") 
          void props.onErase({ marker: false, color: [0, 0, 0], width: tool.width, points: made }).then((ok) => ok || setLine(null));
        else if (tool.kind === "draw") {
          const { marker, color, width } = tool;
          const now = latest.current;
          now.live({ ...now.edit, strokes: [...now.edit.strokes, { marker, color, width, points: made }] });
          now.done();
        }
      },
    );
  };

  // React listens to the wheel without being able to stop it.
  const wheel = useRef<(e: WheelEvent) => void>(() => {});
  wheel.current = (e) => {
    e.preventDefault();
    const step = e.deltaMode === 1 ? 24 : 1;
    if (!e.ctrlKey) return setMiddle([center[0] + (e.deltaX * step) / css, center[1] + (e.deltaY * step) / css]);
    const next = clamp(css * size.dpr * Math.exp((-e.deltaY * step) / 300), ZOOMS[0], ZOOMS[ZOOMS.length - 1]);
    const [x, y] = at(e);
    const k = 1 / css - size.dpr / next;
    setMiddle([center[0] + (x - size.w / 2) * k, center[1] + (y - size.h / 2) * k]);
    props.onZoom(next);
  };
  useEffect(() => {
    const on = box.current!;
    const turn = (e: WheelEvent) => wheel.current(e);
    on.addEventListener("wheel", turn, { passive: false });
    return () => on.removeEventListener("wheel", turn);
  }, []);

  const c = edit.crop ?? { x: 0, y: 0, w: 1, h: 1 };
  const cropBox = place({ x: c.x * full.w, y: c.y * full.h, w: c.w * full.w, h: c.h * full.h });
  const grab = (side: string) => (e: Press) => {
    if (e.button !== 0) return;
    const [x, y] = at(e);
    const ratio = tool.kind === "crop" ? tool.ratio : null;
    follow(
      e,
      (now) => {
        const [nx, ny] = at(now);
        latest.current.live({ ...latest.current.edit, crop: drag(c, side, (nx - x) / css / full.w, (ny - y) / css / full.h, full, ratio) });
      },
      () => latest.current.done(),
    );
  };
  const nudge = (e: React.KeyboardEvent) => {
    const by = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!by) return;
    e.preventDefault();
    const step = e.shiftKey ? 10 : 1;
    // With Alt it is the corner that moves.
    const ratio = tool.kind === "crop" ? tool.ratio : null;
    props.live({ ...edit, crop: drag(c, e.altKey ? "se" : "", (by[0] * step) / full.w, (by[1] * step) / full.h, full, ratio) });
  };

  const moveLamp = (index: number) => (e: Press) => {
    if (e.button !== 0 || !toFile) return;
    props.onLamp(index);
    follow(
      e,
      (now) => {
        const [x, y] = apply(toFile, ...at(now));
        const { edit, live } = latest.current;
        const lamps = edit.lamps.map((lamp, i): Lamp => (i === index ? { ...lamp, x: clamp(x / file[0], 0, 1), y: clamp(y / file[1], 0, 1) } : lamp));
        live({ ...edit, lamps });
      },
      () => latest.current.done(),
    );
  };

  const paints = tool.kind === "draw" || tool.kind === "erase";
  const ink = tool.kind === "draw" ? `rgb(${tool.color.join(" ")})` : "var(--accent)";
  return (
    <div
      ref={box}
      className={`stage tool-${tool.kind}`}
      onPointerDown={press}
      onPointerMove={(e) => paints && setCursor(at(e))}
      onPointerLeave={() => setCursor(null)}
    >
      <canvas ref={canvas} role="img" aria-label={info.name} style={seen ?? { visibility: "hidden" }} />
      {tool.kind === "crop" && size.w > 0 && (
        <div className="crop" style={cropBox} tabIndex={0} role="group" aria-label={t("Crop")} onPointerDown={grab("")} onKeyDown={nudge} onKeyUp={props.done}>
          <i className="thirds" />
          {SIDES.map((side) => (
            <b key={side} className={`grip ${side}`} data-side={side} onPointerDown={grab(side)} />
          ))}
        </div>
      )}
      {line && paints && (
        <svg className="ink" aria-hidden="true">
          <polyline
            points={(line.length > 1 ? line : [line[0], [line[0][0] + 0.01, line[0][1]]]).map((p) => p.join(",")).join(" ")}
            fill="none"
            stroke={ink}
            strokeOpacity={tool.kind === "erase" ? 0.45 : tool.marker ? 0.4 : 1}
            strokeWidth={brush}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      )}
      {cursor && paints && !props.busy && (
        <i className={`brush ${tool.kind}`} style={{ left: cursor[0], top: cursor[1], width: Math.max(4, brush), height: Math.max(4, brush) }} />
      )}
      {tool.kind === "lamps" &&
        toStage &&
        edit.lamps.map((lamp, index) => {
          const [x, y] = apply(toStage, lamp.x * file[0], lamp.y * file[1]);
          return (
            <button
              type="button"
              key={index}
              className={`lamp ${index === tool.picked ? "on" : ""}`}
              aria-label={t("Light {n}", { n: index + 1 })}
              style={{ left: x, top: y, background: `rgb(${lamp.color.join(" ")})` }}
              onPointerDown={moveLamp(index)}
            />
          );
        })}
      {props.busy && (
        <div className="busy" role="status">
          <i />
          {props.busy}
        </div>
      )}
      {props.children}
    </div>
  );
}

function touches(stroke: Stroke, [x, y]: Point, near: number) {
  const reach = near + stroke.width / 2;
  return stroke.points.some(([ax, ay], i) => {
    const [bx, by] = stroke.points[i + 1] ?? [ax, ay];
    const long = (bx - ax) ** 2 + (by - ay) ** 2;
    const k = long ? clamp(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / long, 0, 1) : 0;
    return Math.hypot(x - ax - k * (bx - ax), y - ay - k * (by - ay)) <= reach;
  });
}
