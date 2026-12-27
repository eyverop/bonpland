import { useRef, useState, type PointerEvent } from "react";
import { Eraser, Highlighter, Pen, Pencil, PenTool, Redo2, Undo2 } from "lucide-react";
import { call } from "./bridge";
import { t } from "./i18n";
import { Sheet } from "./sheets";
import type { Attachment } from "./types";

const tools = { Pen: PenTool, Monoline: Pen, Pencil, Marker: Highlighter, Eraser };
type Point = { x: number; y: number; pressure: number };
type Stroke = { tool: keyof typeof tools; color: string; width: number; points: Point[] };

// Keep the strokes until Done so undoing an eraser stroke restores the ink underneath.
function paint(ctx: CanvasRenderingContext2D, stroke: Stroke) {
  const { tool, color, width, points } = stroke;
  ctx.strokeStyle = tool === "Eraser" ? "#fff" : color;
  ctx.globalAlpha = tool === "Marker" ? 0.35 : tool === "Pencil" ? 0.68 : 1;
  ctx.lineCap = tool === "Marker" ? "square" : "round";
  ctx.lineJoin = "round";
  const first = points[0];
  ctx.beginPath();
  ctx.moveTo(first.x - 0.01, first.y);
  for (const p of points) {
    ctx.lineWidth = width * (tool === "Marker" ? 5 : tool === "Eraser" ? 8 : tool === "Pencil" ? 0.55 : tool === "Pen" ? 0.4 + p.pressure * 1.5 : 1);
    ctx.lineTo(p.x, p.y);
    if (tool === "Pen") {
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(p.x, p.y);
    }
  }
  ctx.stroke();
  ctx.globalAlpha = 1;
}

export function Drawing({ onClose, onInsert }: { onClose(): void; onInsert(image: Attachment): void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const paper = useRef<HTMLCanvasElement | null>(null);
  const active = useRef<Stroke | null>(null);
  const [ink, setInk] = useState("#222226");
  const [width, setWidth] = useState(5);
  const [tool, setTool] = useState<Stroke["tool"]>("Pen");
  const [strokes, setStrokes] = useState<Stroke[]>([]);
  const [undone, setUndone] = useState<Stroke[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [discard, setDiscard] = useState(false);
  const render = (items: Stroke[]) => {
    const page = canvas.current!;
    const ctx = page.getContext("2d")!;
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, page.width, page.height);
    for (const stroke of items) paint(ctx, stroke);
    setStrokes(items);
  };
  const point = (e: PointerEvent<HTMLCanvasElement>) => {
    const page = e.currentTarget, rect = page.getBoundingClientRect();
    return { x: (e.clientX - rect.left) * page.width / rect.width, y: (e.clientY - rect.top) * page.height / rect.height, pressure: e.pressure || 0.5 };
  };
  const preview = () => {
    const ctx = canvas.current!.getContext("2d")!;
    ctx.drawImage(paper.current!, 0, 0);
    paint(ctx, active.current!);
  };
  const insert = async () => {
    setBusy(true);
    try {
      const data = canvas.current!.toDataURL("image/png").split(",")[1];
      onInsert(await call<Attachment>("attach", { name: t("Drawing") + ".png", mime: "image/png", data }));
    } catch (error) {
      setError(String(error));
      setBusy(false);
    }
  };
  const cancel = () => { if (!busy) strokes.length ? setDiscard(true) : onClose(); };
  return (
    <Sheet label={t("Drawing")} wide onClose={cancel}>
      <div className="sketch">
        <header>
          <button className="button" disabled={busy} onClick={discard ? () => setDiscard(false) : cancel}>{t("Cancel")}</button>
          <strong>{t(discard ? "Discard drawing?" : "Drawing")}</strong>
          {discard ? <button className="button danger-text" onClick={onClose}>{t("Delete")}</button> :
            <button className="button primary" disabled={busy || !strokes.length} onClick={insert}>{t("Done")}</button>}
        </header>
        {error && <div role="alert">{error}</div>}
        <canvas width="1280" height="720" aria-label={t("Drawing")}
          onPointerDown={(e) => {
            if (busy || active.current || e.button !== 0) return;
            setDiscard(false);
            const page = e.currentTarget;
            page.setPointerCapture(e.pointerId);
            paper.current ??= document.createElement("canvas");
            paper.current.width = page.width;
            paper.current.height = page.height;
            const ctx = paper.current.getContext("2d")!;
            ctx.fillStyle = "#fff";
            ctx.fillRect(0, 0, page.width, page.height);
            ctx.drawImage(page, 0, 0);
            active.current = { tool, color: ink, width, points: [point(e)] };
            preview();
          }}
          onPointerMove={(e) => {
            if (!active.current || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
            active.current.points.push(point(e));
            preview();
          }}
          onLostPointerCapture={() => {
            if (active.current) {
              setStrokes([...strokes, active.current]);
              setUndone([]);
              active.current = null;
            }
          }}
        />
        <div className="tool-group">
          {(Object.keys(tools) as Stroke["tool"][]).map((key) => {
            const Icon = tools[key];
            return <button key={key} className="icon-button" title={t(key)} aria-pressed={tool === key} onClick={() => setTool(key)}><Icon size={18} /></button>;
          })}
          <input type="color" value={ink} title={t("Ink color")} onChange={(e) => setInk(e.target.value)} />
          <input type="range" min="1" max="18" value={width} title={t("Stroke width")} onChange={(e) => setWidth(Number(e.target.value))} />
          <button className="icon-button" title={t("Undo")} disabled={!strokes.length || busy} onClick={() => { setUndone([...undone, strokes.at(-1)!]); render(strokes.slice(0, -1)); }}><Undo2 size={17} /></button>
          <button className="icon-button" title={t("Redo")} disabled={!undone.length || busy} onClick={() => { render([...strokes, undone.at(-1)!]); setUndone(undone.slice(0, -1)); }}><Redo2 size={17} /></button>
        </div>
      </div>
    </Sheet>
  );
}
