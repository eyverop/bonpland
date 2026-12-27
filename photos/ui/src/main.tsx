// Photos: crop, enhance, repair and stylize a picture. The pixels are made by ../native; this shows them and asks.
import { ArrowLeft, Bandage, Crop, Eraser, Highlighter, ImagePlus, Maximize, Paintbrush, Pen, PenTool, Redo2, SplitSquareHorizontal, SunMedium, Undo2, ZoomIn, ZoomOut, ChevronDown } from "lucide-react";
import { useCallback, useEffect, useLayoutEffect, useReducer, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { call, listen } from "./bridge";
import { cropped, type Edit, type Info, NEW, type Rgb, rotate, same, type Stroke } from "./edit";
import { setLanguage, t } from "./i18n";
import { changed, CropPanel, EnhancePanel, type Open, ratioOf, RepairPanel, StylizePanel } from "./panels";
import { Dialog, type Icon, IconButton, Menu, type Question, Slider, Swatches } from "./parts";
import { Stage, type Tool, type Zoom, ZOOMS } from "./stage";
import "./style.css";

type Start = { language: string; dark: boolean; insets: { left: number; right: number } };
type Task = "erase" | "background" | "depth";
type Tab = "crop" | "enhance" | "repair" | "stylize";

// ------------------------------------------------------------------------------------------- history

type History = { past: Edit[]; now: Edit; future: Edit[]; before: Edit | null };
type Step = { do: "live" | "set" | "new"; edit: Edit } | { do: "done" | "undo" | "redo" };
const EMPTY: History = { past: [], now: NEW, future: [], before: null };

function settle(h: History): History {
  if (!h.before) return h;
  if (same(h.before, h.now)) return { ...h, before: null };
  return { past: [...h.past, h.before], now: h.now, future: [], before: null };
}
function step(h: History, a: Step): History {
  if (a.do === "new") return { ...EMPTY, now: a.edit };
  if (a.do === "live") return { ...h, before: h.before ?? h.now, now: a.edit };
  if (a.do === "set") return settle({ ...h, before: h.before ?? h.now, now: a.edit });
  const s = settle(h);
  if (a.do === "undo" && s.past.length) return { ...s, past: s.past.slice(0, -1), now: s.past[s.past.length - 1], future: [s.now, ...s.future] };
  if (a.do === "redo" && s.future.length) return { ...s, past: [...s.past, s.now], now: s.future[0], future: s.future.slice(1) };
  return s;
}

// ----------------------------------------------------------------------------------------- the window

const TABS: [Tab, string, Icon][] = [
  ["crop", "Crop", Crop],
  ["enhance", "Enhance", SunMedium],
  ["repair", "Repair", Bandage],
  ["stylize", "Stylize", Paintbrush],
];
const INKS: Rgb[] = [
  [29, 29, 31],
  [255, 255, 255],
  [255, 59, 48],
  [255, 204, 0],
  [52, 199, 89],
  [0, 122, 255],
  [175, 82, 222],
];
const megabytes = (bytes: number) => `${Math.max(1, Math.round(bytes / 1e6))} MB`;

function App({ start }: { start: Start }) {
  const [info, setInfo] = useState<Info | null>(null);
  const [history, act] = useReducer(step, EMPTY);
  const [tab, setTab] = useState<Tab>("crop");
  const [aspect, setAspect] = useState("Freeform");
  const [section, setSection] = useState<Open>("light");
  const [picked, pick] = useState(0);
  const [brush, setBrush] = useState(40);
  const [drawing, setDrawing] = useState<"" | "pen" | "marker" | "rub">("");
  const [ink, setInk] = useState<Rgb>(INKS[2]);
  const [thick, setThick] = useState(12);
  const [comparing, compare] = useState(false);
  const [zoom, setZoom] = useState<Zoom>(null);
  const [scale, setScale] = useState(1);
  const [busy, setBusy] = useState("");
  const [question, ask] = useState<Question | null>(null);
  const [notice, setNotice] = useState("");
  const [insets, setInsets] = useState(start.insets);
  const [dark, setDark] = useState(start.dark);
  const [failed, setFailed] = useState(false);
  const title = useRef<HTMLDivElement>(null);

  const edit = history.now;
  const dirty = changed(edit);
  const live = useCallback((edit: Edit) => act({ do: "live", edit }), []);
  const set = useCallback((edit: Edit) => act({ do: "set", edit }), []);
  const done = useCallback(() => act({ do: "done" }), []);

  const wrong = (error: unknown) => {
    const why = (error as Error).message;
    const known: Record<string, string> = {
      offline: "There is no connection. Everything else still works.",
      damaged: "The download was damaged. Try again.",
      full: "There is not enough space on the disk.",
    };
    if (why !== "cancelled") setNotice(known[why] ? t(known[why]) : t("Something went wrong: {why}", { why }));
  };

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    void call("look", { dark });
  }, [dark]);
  useEffect(() => {
    if (!notice) return;
    const wait = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(wait);
  }, [notice]);
  useLayoutEffect(() => {
    const tell = () => {
      const r = title.current!.getBoundingClientRect();
      title.current!.style.setProperty("--off", `${innerWidth - 2 * r.left - r.width}px`);
      void call("strip", { x: r.left, width: r.width });
    };
    const watch = new ResizeObserver(tell);
    watch.observe(title.current!);
    return () => watch.disconnect();
  }, [insets]);

  // ------------------------------------------------------------------------------------------- files
  const fresh = (info: Info) => {
    setInfo(info);
    act({ do: "new", edit: NEW });
    setAspect("Freeform");
    setZoom(null);
    pick(0);
  };
  const open = async (path: string) => {
    try {
      fresh(await call<Info>("open", { path }));
      setFailed(false);
    } catch {
      setInfo(null);
      setFailed(true);
    }
  };
  const save = async (): Promise<boolean> => {
    if (!info || busy) return false;
    if (!info.writable) return saveCopy();
    try {
      setBusy(t("Save"));
      fresh(await call<Info>("save", { state: edit }));
      setNotice(t("Saved"));
      return true;
    } catch (error) {
      setBusy("");
      return refused(error as Error);
    } finally {
      setBusy("");
    }
  };
  const saveCopy = async (png = false): Promise<boolean> => {
    if (!info || busy) return false;
    const dot = info.name.lastIndexOf(".");
    const [stem, end] = dot > 0 ? [info.name.slice(0, dot), info.name.slice(dot)] : [info.name, ".png"];
    const name = `${stem} (2)${png || !info.writable ? ".png" : end}`;
    try {
      const path = await call<string | null>("choose_save", { title: t("Save as a copy…"), name, path: info.path });
      if (!path) return false;
      setBusy(t("Save"));
      fresh(await call<Info>("save", { state: edit, path }));
      setNotice(t("Saved"));
      return true;
    } catch (error) {
      setBusy("");
      return refused(error as Error);
    } finally {
      setBusy("");
    }
  };
  const refused = async (error: Error): Promise<boolean> => {
    if (error.message === "needs-png") return saveCopy(true);
    if (error.message === "changed") setNotice(t("Another program changed this file. Save your edit as a copy."));
    else setNotice(t("The picture was not saved: {why}", { why: error.message }));
    return false;
  };
  /** Goes on once nothing would be lost. */
  const guard = (then: () => void) => {
    if (!dirty || !info) return then();
    ask({
      title: t("Save the changes to “{name}”?", { name: info.name }),
      text: t("If you don’t save them, they will be lost."),
      buttons: [
        { label: t("Save"), main: true, act: () => void save().then((ok) => ok && then()) },
        { label: t("Don’t Save"), act: then },
        { label: t("Cancel") },
      ],
    });
  };
  const close = () => guard(() => void call("closed"));
  const choose = () =>
    guard(async () => {
      const path = await call<string | null>("choose_open", { title: t("Open a picture") });
      if (path) void open(path);
    });

  // ------------------------------------------------------------------------------------------ models
  const model = async (task: Task): Promise<boolean> => {
    const { bytes } = await call<{ bytes: number }>("need", { task });
    if (!bytes) return true;
    const yes = await new Promise<boolean>((answer) =>
      ask({
        title: t("Download what this needs?"),
        text: t("It is {size} and only once. It works on this computer, and your pictures never leave it.", { size: megabytes(bytes) }),
        buttons: [
          { label: t("Download"), main: true, act: () => answer(true) },
          { label: t("Cancel"), act: () => answer(false) },
        ],
      }),
    );
    if (!yes) return false;
    const show = (done: number, all: number) =>
      ask({
        title: t("Download"),
        text: t("Downloading… {done} of {all}", { done: megabytes(done), all: megabytes(all) }),
        buttons: [{ label: t("Cancel"), act: () => void call("cancel") }],
        progress: done / all,
      });
    show(0, bytes);
    const stop = listen((type, data) => type === "progress" && show(data.done, data.all));
    try {
      await call("fetch", { task });
      return true;
    } finally {
      stop();
      ask(null);
    }
  };
  const ready = async (task: "background" | "depth") => {
    try {
      if (!(await model(task))) return false;
      setBusy(t("Looking at the picture…"));
      await call("prepare", { task, state: edit });
      return true;
    } catch (error) {
      wrong(error);
      return false;
    } finally {
      setBusy("");
    }
  };
  const erase = async (stroke: Stroke) => {
    try {
      if (!(await model("erase"))) return false;
      setBusy(t("Removing…"));
      const { patch } = await call<{ patch: number }>("erase", { state: edit, stroke });
      set({ ...edit, erased: [...edit.erased, patch] });
      return true;
    } catch (error) {
      wrong(error);
      return false;
    } finally {
      setBusy("");
    }
  };

  // ------------------------------------------------------------------------------- keys and the window
  const zoomBy = (way: 1 | -1) => {
    const next = way > 0 ? ZOOMS.find((z) => z > scale * 1.01) : [...ZOOMS].reverse().find((z) => z < scale * 0.99);
    if (next) setZoom(next);
  };
  const keys = (e: KeyboardEvent) => {
    if (question) return;
    if (!e.ctrlKey || e.altKey) {
      if (e.key === "Escape" && drawing) setDrawing("");
      return;
    }
    const plain: Record<string, () => void> = {
      o: choose,
      s: () => void save(),
      w: close,
      z: () => act({ do: "undo" }),
      y: () => act({ do: "redo" }),
      r: () => info && set(rotate(edit, 1)),
      "0": () => setZoom(null),
      "=": () => zoomBy(1),
      "+": () => zoomBy(1),
      "-": () => zoomBy(-1),
    };
    const shifted: Record<string, () => void> = {
      s: () => void saveCopy(),
      z: () => act({ do: "redo" }),
      r: () => info && set(rotate(edit, -1)),
      "+": () => zoomBy(1),
      "=": () => zoomBy(1),
    };
    const does = (e.shiftKey ? shifted : plain)[e.key.toLowerCase()];
    if (!does) return;
    e.preventDefault();
    if (!busy) does();
  };
  const heard = (type: string, data: any) => {
    if (type === "dark") setDark(data);
    else if (type === "insets") setInsets(data);
    else if (type === "open") void open(data);
    else if (type === "close") {
      if (dirty || busy) void call("stay");
      if (!busy) close();
    }
  };
  const latest = useRef({ keys, heard });
  latest.current = { keys, heard };
  // Before "look" is answered: with it come the events that were waiting, and the first one is the picture to open.
  useLayoutEffect(() => {
    const key = (e: KeyboardEvent) => latest.current.keys(e);
    addEventListener("keydown", key);
    const stop = listen((type, data) => latest.current.heard(type, data));
    return () => {
      removeEventListener("keydown", key);
      stop();
    };
  }, []);

  // ------------------------------------------------------------------------------------------- shapes
  const base = info && (edit.original && info.original ? info.original : [info.width, info.height]);
  const unit = base ? Math.min(base[0], base[1]) / 1000 : 1;
  const tool: Tool = !info || comparing
    ? { kind: "pan" }
    : drawing === "rub"
      ? { kind: "rub" }
      : drawing
        ? { kind: "draw", marker: drawing === "marker", color: ink, width: thick * unit * (drawing === "marker" ? 2.5 : 1) }
        : tab === "crop"
          ? { kind: "crop", ratio: ratioOf(aspect, info, edit) }
          : tab === "repair"
            ? { kind: "erase", width: brush * unit }
            : tab === "enhance" && section === "relight" && edit.lamps.length
              ? { kind: "lamps", picked }
              : { kind: "pan" };
  const plain: Edit = { ...NEW, original: edit.original, flip: edit.flip, turn: edit.turn, angle: edit.angle, crop: edit.crop };
  const size = info && cropped(info, edit);
  const edits = info && { info, edit, live, done, set };
  const slide = Math.round(Math.log2(Math.max(scale, 0.05) / 0.05) * 100);

  return (
    <div className="window">
      <header className="top" style={{ paddingLeft: insets.left, paddingRight: insets.right }}>
        <div className="side">
          <div className="tools">
            <IconButton icon={ArrowLeft} label={t("Close")} onClick={close} />
          </div>
          <div className="tools">
            <IconButton icon={SplitSquareHorizontal} label={t("Compare with the original")} on={comparing} disabled={!dirty && !comparing} onClick={() => compare(!comparing)} />
            <button type="button" className="text-button" disabled={!info || (!dirty && !info.kept) || !!busy} onClick={() => set(info!.kept ? { ...NEW, original: true } : NEW)}>
              {t("Revert")}
            </button>
          </div>
          <div className="tools">
            <IconButton icon={Undo2} label={t("Undo")} disabled={!history.past.length || !!busy} onClick={() => act({ do: "undo" })} />
            <IconButton icon={Redo2} label={t("Redo")} disabled={!history.future.length || !!busy} onClick={() => act({ do: "redo" })} />
          </div>
          <div className="tools">
            <IconButton icon={PenTool} label={t("Draw")} on={!!drawing} disabled={!info} onClick={() => setDrawing(drawing ? "" : "pen")} />
          </div>
        </div>
        <div className="title" ref={title}>
          {info && (
            <>
              <strong>{info.name}</strong>
              {dirty && <i className="changed" />}
            </>
          )}
        </div>
        <div className="save">
          <button type="button" disabled={!dirty || !!busy} onClick={() => void save()}>
            {t("Save")}
          </button>
          <Menu
            label={t("Save options")}
            items={[
              { label: t("Save"), keys: "Ctrl+S", disabled: !dirty || !!busy, act: () => void save() },
              { label: t("Save as a copy…"), keys: "Ctrl+Shift+S", disabled: !info || !!busy, act: () => void saveCopy() },
              { label: t("Open…"), keys: "Ctrl+O", disabled: !!busy, act: choose },
            ]}
          >
            <ChevronDown size={15} />
          </Menu>
        </div>
      </header>
      {info && edits && size ? (
        <main>
          <section className="work">
            <Stage
              info={info}
              edit={comparing ? plain : edit}
              tool={tool}
              busy={busy}
              zoom={zoom}
              onZoom={setZoom}
              onScale={setScale}
              live={live}
              done={done}
              onErase={erase}
              onLamp={pick}
              onError={wrong}
            >
              {drawing && (
                <div className="pens" onPointerDown={(e) => e.stopPropagation()}>
                  <IconButton icon={Pen} label={t("Pen")} on={drawing === "pen"} onClick={() => setDrawing("pen")} />
                  <IconButton icon={Highlighter} label={t("Highlighter")} on={drawing === "marker"} onClick={() => setDrawing("marker")} />
                  <IconButton icon={Eraser} label={t("Eraser")} on={drawing === "rub"} onClick={() => setDrawing("rub")} />
                  <Swatches colors={INKS} value={ink} onChange={setInk} />
                  <Slider label={t("Thickness")} min={2} max={60} rest={12} value={thick} onChange={setThick} />
                  <button type="button" className="text-button" onClick={() => setDrawing("")}>
                    {t("Done")}
                  </button>
                </div>
              )}
            </Stage>
            <footer>
              <span className="facts">
                {info.format} · {size.w} × {size.h}
              </span>
              <div className="zoom">
                <IconButton icon={Maximize} label={t("Fit in the window")} on={zoom === null} onClick={() => setZoom(null)} />
                <Menu
                  up
                  label={t("Zoom")}
                  className="percent"
                  items={[
                    { label: t("Fit"), keys: "Ctrl+0", on: zoom === null, act: () => setZoom(null) },
                    ...ZOOMS.map((z) => ({ label: `${z * 100} %`, on: zoom === z, act: () => setZoom(z) })),
                  ]}
                >
                  {Math.round(scale * 100)} %<ChevronDown size={13} />
                </Menu>
                <IconButton icon={ZoomOut} label={t("Zoom out")} onClick={() => zoomBy(-1)} />
                <input
                  type="range"
                  aria-label={t("Zoom")}
                  aria-valuetext={`${Math.round(scale * 100)} %`}
                  min={100}
                  max={732}
                  value={slide}
                  style={{ "--low": "0%", "--high": `${Math.min(100, Math.max(0, ((slide - 100) / 632) * 100))}%` } as React.CSSProperties}
                  onChange={(e) => setZoom(0.05 * 2 ** (Number(e.target.value) / 100))}
                />
                <IconButton icon={ZoomIn} label={t("Zoom in")} onClick={() => zoomBy(1)} />
              </div>
            </footer>
          </section>
          <aside>
            <div className="tabs" role="tablist">
              {TABS.map(([name, label, Glyph]) => (
                <button
                  type="button"
                  role="tab"
                  key={name}
                  aria-selected={tab === name}
                  onClick={() => {
                    setTab(name);
                    setDrawing("");
                    compare(false);
                    void call("rest");
                  }}
                >
                  <Glyph size={19} strokeWidth={1.7} />
                  <span>{t(label)}</span>
                </button>
              ))}
            </div>
            <div className="panel" role="tabpanel" inert={!!busy || comparing}>
              {tab === "crop" && <CropPanel {...edits} aspect={aspect} setAspect={setAspect} />}
              {tab === "enhance" && <EnhancePanel {...edits} open={section} setOpen={setSection} picked={picked} pick={pick} ready={ready} />}
              {tab === "repair" && <RepairPanel brush={brush} setBrush={setBrush} />}
              {tab === "stylize" && <StylizePanel {...edits} />}
            </div>
          </aside>
        </main>
      ) : (
        <main className="nothing">
          <ImagePlus size={44} strokeWidth={1.2} />
          <p>{t(failed ? "This picture could not be opened." : "Open a picture")}</p>
          <button type="button" className="wide-button" onClick={choose}>
            {t("Open…")}
          </button>
        </main>
      )}
      {notice && (
        <div className="notice" role="status">
          {notice}
        </div>
      )}
      {question && <Dialog question={question} close={() => ask(null)} />}
    </div>
  );
}

async function begin() {
  const start = await call<Start>("start");
  setLanguage(start.language);
  createRoot(document.getElementById("root")!).render(<App start={start} />);
}

void begin();
