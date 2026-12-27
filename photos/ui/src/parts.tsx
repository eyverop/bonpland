import { ChevronDown } from "lucide-react";
import { type ComponentType, type ReactNode, useEffect, useRef, useState } from "react";
import type { Rgb } from "./edit";
import { t } from "./i18n";

export type Icon = ComponentType<{ size?: number; strokeWidth?: number }>;

export function IconButton(props: { icon: Icon; label: string; onClick(): void; on?: boolean; disabled?: boolean }) {
  const { icon: Glyph, label } = props;
  return (
    <button
      type="button"
      className={`icon-button ${props.on ? "on" : ""}`}
      aria-label={label}
      title={label}
      aria-pressed={props.on}
      disabled={props.disabled}
      onClick={props.onClick}
    >
      <Glyph size={17} strokeWidth={1.8} />
    </button>
  );
}

/** Fills from its resting value, and goes back to it with a double click. */
export function Slider(props: {
  label: string;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  rest?: number;
  unit?: string;
  onChange(value: number): void;
  onDone?(): void;
}) {
  const { min = -100, max = 100, rest = 0, value } = props;
  const at = (v: number) => ((v - min) / (max - min)) * 100;
  const [low, high] = [at(rest), at(value)].sort((a, b) => a - b);
  return (
    <label className="slider">
      <span className="slider-head">
        <span>{props.label}</span>
        <output>
          {value}
          {props.unit}
        </output>
      </span>
      <input
        type="range"
        min={min}
        max={max}
        step={props.step ?? 1}
        value={value}
        style={{ "--low": `${low}%`, "--high": `${high}%` } as React.CSSProperties}
        onChange={(e) => props.onChange(Number(e.target.value))}
        onPointerUp={props.onDone}
        onKeyUp={props.onDone}
        onDoubleClick={() => {
          props.onChange(rest);
          props.onDone?.();
        }}
      />
    </label>
  );
}

export function Section(props: { icon: Icon; title: string; open: boolean; onToggle(): void; changed?: boolean; children: ReactNode }) {
  const Glyph = props.icon;
  return (
    <section className={`section ${props.open ? "open" : ""}`}>
      <button type="button" className="section-head" aria-expanded={props.open} onClick={props.onToggle}>
        <Glyph size={17} strokeWidth={1.8} />
        <span>{props.title}</span>
        {props.changed && <i className="changed" />}
        <ChevronDown className="chevron" size={16} />
      </button>
      <div className="section-body" inert={!props.open}>
        <div>{props.children}</div>
      </div>
    </section>
  );
}

const hex = (c: Rgb) => `#${c.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
const rgb = (text: string) => [1, 3, 5].map((at) => parseInt(text.slice(at, at + 2), 16)) as Rgb;

export function Swatches(props: { colors: Rgb[]; value: Rgb; onChange(color: Rgb): void }) {
  const now = hex(props.value);
  const known = props.colors.some((c) => hex(c) === now);
  return (
    <div className="swatches">
      {props.colors.map((c) => (
        <button
          type="button"
          key={hex(c)}
          className={hex(c) === now ? "on" : ""}
          aria-label={hex(c)}
          aria-pressed={hex(c) === now}
          style={{ background: hex(c) }}
          onClick={() => props.onChange(c)}
        />
      ))}
      <label className={`any ${known ? "" : "on"}`} title={t("Another color")}>
        <input type="color" aria-label={t("Another color")} value={now} onChange={(e) => props.onChange(rgb(e.target.value))} />
      </label>
    </div>
  );
}

export type Item = { label: string; keys?: string; disabled?: boolean; on?: boolean; act(): void };

/** A menu under what opens it. */
export function Menu(props: { items: Item[]; up?: boolean; label: string; className?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>("[role^=menuitem]:not(:disabled)")?.focus();
    const away = (e: PointerEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    addEventListener("pointerdown", away, true);
    return () => removeEventListener("pointerdown", away, true);
  }, [open]);
  const keys = (e: React.KeyboardEvent) => {
    if (!open) return;
    if (e.key === "Escape") {
      setOpen(false);
      box.current?.querySelector("button")?.focus();
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const all = [...box.current!.querySelectorAll<HTMLElement>("[role^=menuitem]:not(:disabled)")];
      const at = all.indexOf(document.activeElement as HTMLElement);
      all[(at + (e.key === "ArrowDown" ? 1 : -1) + all.length) % all.length]?.focus();
    } else return;
    e.preventDefault();
    e.stopPropagation();
  };
  return (
    <div className="menu-box" ref={box} onKeyDown={keys}>
      <button type="button" className={props.className} aria-label={props.label} title={props.label} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        {props.children}
      </button>
      {open && (
        <div className={`menu ${props.up ? "up" : ""}`} role="menu">
          {props.items.map((item) => (
            <button
              type="button"
              role={item.on === undefined ? "menuitem" : "menuitemradio"}
              aria-checked={item.on}
              key={item.label}
              disabled={item.disabled}
              onClick={() => {
                setOpen(false);
                item.act();
              }}
            >
              <span>{item.label}</span>
              {item.keys && <kbd>{item.keys}</kbd>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export type Question = { title: string; text: string; buttons: { label: string; main?: boolean; act?(): void }[]; progress?: number };

/** Escape is the last button, and Enter the main one. */
export function Dialog({ question, close }: { question: Question; close(): void }) {
  const main = useRef<HTMLButtonElement>(null);
  useEffect(() => main.current?.focus(), [question.title]);
  const pick = (button: Question["buttons"][number]) => {
    close();
    button.act?.();
  };
  return (
    <div
      className="veil"
      onKeyDown={(e) => {
        e.stopPropagation();
        if (e.key === "Escape") pick(question.buttons[question.buttons.length - 1]);
      }}
    >
      <div className="dialog" role="alertdialog" aria-modal="true" aria-labelledby="ask" aria-describedby="why">
        <h2 id="ask">{question.title}</h2>
        <p id="why">{question.text}</p>
        {question.progress !== undefined && <progress value={question.progress} max={1} />}
        <div className="dialog-buttons">
          {question.buttons.map((button) => (
            <button type="button" key={button.label} ref={button.main ? main : undefined} className={button.main ? "main" : ""} onClick={() => pick(button)}>
              {button.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
