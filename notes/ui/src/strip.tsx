// The top of the window: its buttons, back and forward, and the tabs. What is left over moves the window.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, FileText, FolderPlus, PanelLeft, PenSquare, Plus, X } from "lucide-react";
import { call } from "./bridge";
import { t } from "./i18n";
import type { Tab } from "./types";

type Props = {
  tabs: { tab: Tab; title: string }[];
  active: string;
  insets: { left: number; right: number };
  canBack: boolean;
  canForward: boolean;
  wide: boolean; // the sidebar is there and takes the window buttons
  onSidebar(): void;
  onFolder(): void;
  onStep(by: number): void;
  onNewNote(): void;
  onActivate(id: string): void;
  onClose(id: string): void;
  onNewTab(): void;
  onReorder(from: number, to: number): void;
  onMenu(id: string, event: React.MouseEvent): void;
};

export function Strip({ tabs, active, insets, wide, canBack, canForward, onSidebar, onFolder, onStep, onNewNote, onActivate, onClose, onNewTab, onReorder, onMenu }: Props) {
  const list = useRef<HTMLDivElement>(null);
  const handle = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<{ id: string; by: number } | null>(null);

  // The application puts its own handle over this place, to move the window as any other.
  useLayoutEffect(() => {
    const tell = () => {
      const { left, width } = handle.current!.getBoundingClientRect();
      call("strip", { x: Math.round(left), width: Math.round(width) }).catch(() => {});
    };
    const observer = new ResizeObserver(tell);
    observer.observe(handle.current!);
    observer.observe(list.current!);
    addEventListener("resize", tell); // it also moves without changing size
    return () => (observer.disconnect(), removeEventListener("resize", tell));
  }, [wide, tabs.length, insets.left]);
  useEffect(() => void list.current?.querySelector(".tab.on")?.scrollIntoView({ block: "nearest", inline: "nearest" }), [active, tabs.length]);

  const press = (event: React.PointerEvent, id: string) => {
    if (event.button !== 0 || (event.target as HTMLElement).closest(".tab-close")) return;
    onActivate(id);
    const start = event.clientX;
    const boxes = [...list.current!.querySelectorAll<HTMLElement>(".tab")].map((tab) => tab.offsetLeft + tab.offsetWidth / 2);
    const from = tabs.findIndex((item) => item.tab.id === id);
    let by = 0;
    let moving = false;
    const move = (next: PointerEvent) => {
      by = next.clientX - start;
      if (moving || Math.abs(by) > 5) (moving = true), setDrag({ id, by });
    };
    const end = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
      setDrag(null);
      if (!moving) return;
      const at = boxes[from] + by;
      const to = boxes.filter((box, index) => index !== from && box < at).length;
      if (to !== from) onReorder(from, to);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
  };

  return (
    <header className="strip" style={{ paddingLeft: insets.left, paddingRight: insets.right }}>
      <div className="head-tools">
        <button className="icon-button head-folder" title={t("New folder")} onClick={onFolder}>
          <FolderPlus size={17} />
        </button>
        <button className="icon-button head-sidebar" title={t("Show or hide the sidebar")} onClick={onSidebar}>
          <PanelLeft size={17} />
        </button>
      </div>
      <button className="icon-button nav-tool" title={t("Back (Alt+Left)")} disabled={!canBack} onClick={() => onStep(-1)}>
        <ChevronLeft size={17} />
      </button>
      <button className="icon-button nav-tool" title={t("Forward (Alt+Right)")} disabled={!canForward} onClick={() => onStep(1)}>
        <ChevronRight size={17} />
      </button>
      <button className="icon-button nav-tool compose-tool" title={t("New note (Ctrl+N)")} onClick={onNewNote}>
        <PenSquare size={15} />
      </button>
      <div className="tabs" role="tablist" ref={list}>
        {tabs.map(({ tab, title }) => (
          <div
            key={tab.id}
            role="tab"
            tabIndex={tab.id === active ? 0 : -1}
            aria-selected={tab.id === active}
            className={`tab ${tab.id === active ? "on" : ""} ${tab.file?.dirty ? "dirty" : ""} ${drag?.id === tab.id ? "dragged" : ""}`}
            style={drag?.id === tab.id ? { transform: `translateX(${drag.by}px)` } : undefined}
            title={tab.file?.path || title}
            onPointerDown={(event) => press(event, tab.id)}
            onAuxClick={(event) => event.button === 1 && onClose(tab.id)}
            onContextMenu={(event) => (event.preventDefault(), onMenu(tab.id, event))}
            onKeyDown={(event) => {
              const index = tabs.findIndex((item) => item.tab.id === tab.id);
              const next = tabs[index + (event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0)];
              if (next && next.tab !== tab) onActivate(next.tab.id);
            }}
          >
            {tab.file ? <FileText size={14} /> : <span className="brand-mark tiny" aria-hidden />}
            <span className="tab-title">{title}</span>
            <button className="tab-close" tabIndex={-1} title={tab.file?.dirty ? t("Unsaved changes") : t("Close tab (Ctrl+W)")} aria-label={t("Close tab")} onClick={() => onClose(tab.id)}>
              <i aria-hidden />
              <X size={13} />
            </button>
          </div>
        ))}
      </div>
      <button className="icon-button nav-tool" title={t("New tab (Ctrl+T)")} onClick={onNewTab}>
        <Plus size={16} />
      </button>
      <div className="handle" ref={handle} />
    </header>
  );
}
