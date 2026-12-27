// What each tab of the panel offers.
import { Blend, FlipHorizontal2, FlipVertical2, Info as InfoIcon, Lamp as LampIcon, Palette, Plus, RotateCcw, RotateCw, Sun, Trash2, WandSparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { pixels } from "./bridge";
import { COLOR, type ColorKey, type Edit, frame, type Info, LIGHT, type LightKey, mirror, NEW, type Rgb, rotate, same, shape } from "./edit";
import { t } from "./i18n";
import { IconButton, Section, Slider, Swatches } from "./parts";

export type Edits = {
  info: Info;
  edit: Edit;
  /** While something is dragged; `done` makes one step of it all. */
  live(edit: Edit): void;
  done(): void;
  set(edit: Edit): void;
};

const RATIOS: [string, number | null][] = [
  ["Freeform", null],
  ["Original", 0],
  ["Square", 1],
  ["9:16", 9 / 16],
  ["16:9", 16 / 9],
  ["4:5", 4 / 5],
  ["5:4", 5 / 4],
  ["3:4", 3 / 4],
  ["4:3", 4 / 3],
  ["2:3", 2 / 3],
  ["3:2", 3 / 2],
  ["5:7", 5 / 7],
  ["7:5", 7 / 5],
  ["1:2", 1 / 2],
  ["2:1", 2],
  ["Instagram story", 9 / 16],
  ["Instagram post", 4 / 5],
  ["Facebook post", 1.91],
  ["X cover", 3],
  ["YouTube", 16 / 9],
  ["LinkedIn cover", 4],
  ["LinkedIn post", 1.91],
];

/** What the frame has to keep, in width over height. */
export function ratioOf(name: string, info: Info, edit: Edit) {
  const ratio = RATIOS.find((r) => r[0] === name)?.[1] ?? null;
  const f = frame(info, edit);
  return ratio === 0 ? f.w / f.h : ratio;
}

export function CropPanel({ info, edit, live, done, set, aspect, setAspect }: Edits & { aspect: string; setAspect(name: string): void }) {
  const turn = (next: Edit) => {
    const ratio = ratioOf(aspect, info, next);
    set(ratio && next.turn % 2 !== edit.turn % 2 ? shape(info, next, ratio) : next);
  };
  return (
    <>
      <div className="group">
        <Slider label={t("Straighten")} min={-45} max={45} step={0.5} unit="°" value={edit.angle} onChange={(angle) => live({ ...edit, angle })} onDone={done} />
      </div>
      <div className="group">
        <h3>{t("Rotate")}</h3>
        <div className="turns">
          <IconButton icon={RotateCcw} label={t("Rotate left")} onClick={() => turn(rotate(edit, -1))} />
          <IconButton icon={RotateCw} label={t("Rotate right")} onClick={() => turn(rotate(edit, 1))} />
          <IconButton icon={FlipHorizontal2} label={t("Flip horizontally")} onClick={() => set(mirror(edit, false))} />
          <IconButton icon={FlipVertical2} label={t("Flip vertically")} onClick={() => set(mirror(edit, true))} />
        </div>
      </div>
      <div className="group">
        <h3>{t("Aspect ratio")}</h3>
        <div className="grid ratios" role="radiogroup" aria-label={t("Aspect ratio")}>
          {RATIOS.map(([name, ratio]) => {
            const f = frame(info, edit);
            const r = ratio || (name === "Original" ? f.w / f.h : 1);
            const w = r >= 1 ? 26 : 26 * r;
            return (
              <button
                type="button"
                role="radio"
                aria-checked={aspect === name}
                key={name}
                onClick={() => {
                  setAspect(name);
                  const to = ratioOf(name, info, edit);
                  if (to) set(shape(info, edit, to));
                }}
              >
                <span>
                  <i className={ratio === null ? "free" : ""} style={{ width: w, height: w / r }} />
                </span>
                <em>{t(name)}</em>
              </button>
            );
          })}
        </div>
      </div>
    </>
  );
}

const NAMES: Record<LightKey | ColorKey, string> = {
  brightness: "Brightness",
  exposure: "Exposure",
  contrast: "Contrast",
  highlights: "Highlights",
  shadows: "Shadows",
  vignette: "Vignette",
  saturation: "Saturation",
  warmth: "Warmth",
  tint: "Tint",
};
const LAMPS: Rgb[] = [
  [255, 255, 255],
  [255, 214, 150],
  [255, 159, 90],
  [255, 105, 130],
  [170, 130, 255],
  [90, 170, 255],
  [110, 225, 200],
];
const PAINTS: Rgb[] = [
  [255, 255, 255],
  [29, 29, 31],
  [142, 142, 147],
  [255, 204, 0],
  [255, 105, 97],
  [90, 200, 250],
  [52, 199, 89],
];

export type Open = "" | "light" | "color" | "relight" | "background";

export function EnhancePanel(
  props: Edits & {
    open: Open;
    setOpen(open: Open): void;
    picked: number;
    pick(index: number): void;
    /** Has the model ready, asking for it if it is not there. */
    ready(task: "background" | "depth"): Promise<boolean>;
  },
) {
  const { edit, live, done, set, open, setOpen, picked } = props;
  const toggle = (name: Open) => () => setOpen(open === name ? "" : name);
  const lamp = edit.lamps[picked];
  const change = (part: Partial<typeof lamp>) => ({ ...edit, lamps: edit.lamps.map((l, i) => (i === picked ? { ...l, ...part } : l)) });
  const add = async () => {
    if (!(await props.ready("depth"))) return;
    const place = [
      [0.3, 0.3],
      [0.7, 0.35],
      [0.5, 0.7],
    ][edit.lamps.length];
    set({
      ...edit,
      dim: edit.lamps.length ? edit.dim : 45,
      lamps: [...edit.lamps, { x: place[0], y: place[1], color: LAMPS[1], intensity: 60, softness: 50 }],
    });
    props.pick(edit.lamps.length);
  };
  const kinds: [Edit["background"]["kind"], string][] = [
    ["keep", "Keep"],
    ["blur", "Blur"],
    ["remove", "Remove"],
    ["color", "Change color"],
  ];
  return (
    <>
      <div className="group">
        <button type="button" className={`wide-button ${edit.auto ? "on" : ""}`} aria-pressed={edit.auto > 0} onClick={() => set({ ...edit, auto: edit.auto ? 0 : 100 })}>
          <WandSparkles size={16} strokeWidth={1.8} />
          {t("Auto enhance")}
        </button>
        {edit.auto > 0 && (
          <Slider label={t("Intensity")} min={1} rest={100} value={edit.auto} onChange={(auto) => live({ ...edit, auto })} onDone={done} />
        )}
      </div>
      <Section icon={Sun} title={t("Light")} open={open === "light"} onToggle={toggle("light")} changed={LIGHT.some((k) => edit.light[k])}>
        {LIGHT.map((k) => (
          <Slider key={k} label={t(NAMES[k])} value={edit.light[k]} onChange={(v) => live({ ...edit, light: { ...edit.light, [k]: v } })} onDone={done} />
        ))}
      </Section>
      <Section icon={Palette} title={t("Color")} open={open === "color"} onToggle={toggle("color")} changed={COLOR.some((k) => edit.color[k])}>
        {COLOR.map((k) => (
          <Slider key={k} label={t(NAMES[k])} value={edit.color[k]} onChange={(v) => live({ ...edit, color: { ...edit.color, [k]: v } })} onDone={done} />
        ))}
      </Section>
      <Section icon={LampIcon} title={t("Relight")} open={open === "relight"} onToggle={toggle("relight")} changed={edit.lamps.length > 0}>
        <div className="lamps">
          {edit.lamps.map((l, i) => (
            <button type="button" key={i} className={i === picked ? "on" : ""} aria-pressed={i === picked} onClick={() => props.pick(i)}>
              <i style={{ background: `rgb(${l.color.join(" ")})` }} />
              {t("Light {n}", { n: i + 1 })}
            </button>
          ))}
          {edit.lamps.length < 3 && (
            <button type="button" className="add" onClick={() => void add()}>
              <Plus size={15} />
              {t("Add a light")}
            </button>
          )}
        </div>
        {lamp && (
          <>
            <Swatches colors={LAMPS} value={lamp.color} onChange={(color) => set(change({ color }))} />
            <Slider label={t("Intensity")} min={0} rest={60} value={lamp.intensity} onChange={(intensity) => live(change({ intensity }))} onDone={done} />
            <Slider label={t("Softness")} min={0} rest={50} value={lamp.softness} onChange={(softness) => live(change({ softness }))} onDone={done} />
            <Slider label={t("Darken the rest")} min={0} value={edit.dim} onChange={(dim) => live({ ...edit, dim })} onDone={done} />
            <button
              type="button"
              className="wide-button"
              onClick={() => {
                const lamps = edit.lamps.filter((_, i) => i !== picked);
                set({ ...edit, lamps, dim: lamps.length ? edit.dim : 0 });
                props.pick(Math.max(0, picked - 1));
              }}
            >
              <Trash2 size={15} strokeWidth={1.8} />
              {t("Remove this light")}
            </button>
          </>
        )}
      </Section>
      <Section icon={Blend} title={t("Background")} open={open === "background"} onToggle={toggle("background")} changed={edit.background.kind !== "keep"}>
        <div className="kinds" role="radiogroup" aria-label={t("Background")}>
          {kinds.map(([kind, name]) => (
            <button
              type="button"
              role="radio"
              aria-checked={edit.background.kind === kind}
              key={kind}
              onClick={async () => {
                if (kind === "keep" || (await props.ready("background"))) set({ ...edit, background: { ...edit.background, kind } });
              }}
            >
              {t(name)}
            </button>
          ))}
        </div>
        {edit.background.kind === "blur" && (
          <Slider
            label={t("Intensity")}
            min={0}
            rest={50}
            value={edit.background.blur}
            onChange={(blur) => live({ ...edit, background: { ...edit.background, blur } })}
            onDone={done}
          />
        )}
        {edit.background.kind === "color" && (
          <Swatches colors={PAINTS} value={edit.background.color} onChange={(color) => set({ ...edit, background: { ...edit.background, color } })} />
        )}
      </Section>
    </>
  );
}

export function RepairPanel({ brush, setBrush }: { brush: number; setBrush(size: number): void }) {
  return (
    <div className="group">
      <h3>{t("Remove objects")}</h3>
      <p className="hint">
        <InfoIcon size={15} strokeWidth={1.8} />
        {t("Circle or brush over the area you want to remove.")}
      </p>
      <Slider label={t("Brush size")} min={5} max={200} rest={40} value={brush} onChange={setBrush} />
    </div>
  );
}

const SIDE = 128;
const FEW = 8;

export function StylizePanel({ info, edit, live, done, set }: Edits) {
  const [all, setAll] = useState(false);
  const [names, setNames] = useState<string[]>([]);
  const grid = useRef<HTMLDivElement>(null);
  const sheet = useRef<Uint8ClampedArray<ArrayBuffer> | null>(null);
  const [made, setMade] = useState(0);
  const plain = JSON.stringify({ ...edit, filter: NEW.filter, strokes: [] });
  useEffect(() => {
    let gone = false;
    const wait = setTimeout(async () => {
      try {
        const { answer, data } = await pixels("filters", { state: JSON.parse(plain), side: SIDE });
        if (gone) return;
        sheet.current = data as Uint8ClampedArray<ArrayBuffer>;
        setNames(["", ...answer.names]);
        setMade((n) => n + 1);
      } catch {
        // The filters still work without their little pictures, and the stage tells what is wrong.
      }
    }, 60);
    return () => {
      gone = true;
      clearTimeout(wait);
    };
  }, [plain, info]);
  useEffect(() => {
    grid.current?.querySelectorAll("canvas").forEach((canvas, i) => {
      const size = SIDE * SIDE * 4;
      const part = sheet.current?.slice(i * size, (i + 1) * size);
      if (part?.length === size) canvas.getContext("2d")!.putImageData(new ImageData(part, SIDE, SIDE), 0, 0);
    });
  }, [made, all]);
  const later = names.indexOf(edit.filter.name) >= FEW;
  return (
    <div className="group">
      <h3>{t("Filters")}</h3>
      <div className="grid filters" ref={grid} role="radiogroup" aria-label={t("Filters")}>
        {names.slice(0, all || later ? undefined : FEW).map((name) => (
          <button type="button" role="radio" aria-checked={edit.filter.name === name} key={name} onClick={() => set({ ...edit, filter: { name, amount: 100 } })}>
            <canvas width={SIDE} height={SIDE} aria-hidden="true" />
            <em>{t(name || "Original")}</em>
          </button>
        ))}
      </div>
      {names.length > FEW && !later && (
        <button type="button" className="wide-button" onClick={() => setAll(!all)}>
          {t(all ? "Less" : "More")}
        </button>
      )}
      {edit.filter.name && (
        <Slider
          label={t("Intensity")}
          min={0}
          rest={100}
          value={edit.filter.amount}
          onChange={(amount) => live({ ...edit, filter: { ...edit.filter, amount } })}
          onDone={done}
        />
      )}
    </div>
  );
}

export const changed = (edit: Edit) => !same(edit, NEW);
