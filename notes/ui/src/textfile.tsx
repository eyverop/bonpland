// A text file from the disk in a tab, as in Notepad: plain text, a status bar, and find and replace.
import { forwardRef, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import { call } from "./bridge";
import { many, t } from "./i18n";
import type { Saver } from "./saver";
import type { TextFile } from "./types";

export type FileHandle = { save(as: boolean): Promise<boolean>; find(): void; focus(): void; check(): void };
type Props = {
  tab: string;
  name: string;
  hidden: boolean;
  saver: Saver;
  cursor?: [number, number];
  scroll?: number;
  onState(state: { path: string; name: string; dirty: boolean }): void;
  onSpot(cursor: [number, number], scroll: number): void;
  onError(error: unknown): void;
};

export const FileView = forwardRef<FileHandle, Props>(function FileView(props, ref) {
  const { tab, name, hidden, saver } = props;
  const area = useRef<HTMLTextAreaElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const live = useRef(props);
  live.current = props;
  const [file, setFile] = useState<TextFile | null>(null);
  const [error, setError] = useState("");
  const [place, setPlace] = useState({ line: 1, column: 1, length: 0 });
  const [finding, setFinding] = useState(false);
  const [needle, setNeedle] = useState("");
  const [swap, setSwap] = useState("");

  // The text box owns the text, so a long file is typed in without going through React.
  const show = (next: TextFile, keepText = false) => {
    setFile(next);
    const box = area.current!;
    if (!keepText) box.value = next.text;
    live.current.onState({ path: next.path, name: next.name, dirty: next.dirty });
    measure();
  };
  const measure = () => {
    const box = area.current!;
    const before = box.value.slice(0, box.selectionStart);
    const line = before.split("\n");
    setPlace({ line: line.length, column: line[line.length - 1].length + 1, length: box.value.length });
    live.current.onSpot([box.selectionStart, box.selectionEnd], box.scrollTop);
  };

  useLayoutEffect(() => {
    const { cursor, scroll } = live.current;
    call<TextFile>("file_load", { tab })
      .then((next) => {
        if (!area.current) return;
        show(next);
        area.current.setSelectionRange(...(cursor || [0, 0]));
        area.current.scrollTop = scroll || 0;
        measure();
        if (!live.current.hidden) area.current.focus();
      })
      .catch((problem) => setError(t(problem.message)));
  }, [tab]);
  useEffect(() => void (!hidden && file && !finding && area.current?.focus()), [hidden]);

  const changed = () => {
    const text = area.current!.value;
    const dirty = !file || file.base === null || text !== file.base;
    if (dirty !== file?.dirty) {
      setFile((current) => current && { ...current, dirty });
      live.current.onState({ path: file!.path, name: file!.name, dirty });
    }
    saver.later(`file:${tab}`, () => {
      const now = area.current?.value ?? text;
      return call("file_draft", { tab, text: file && now === file.base ? null : now });
    });
    measure();
  };

  const save = async (as: boolean, force = false): Promise<boolean> => {
    try {
      const path = as ? await call<string | null>("choose_save", { title: t("Save as…"), name: live.current.name }) : null;
      if (as && !path) return false;
      await saver.flush();
      const text = area.current!.value;
      const result = await call<TextFile>("file_save", { tab, text, path, force });
      if (!result.path) return setFile((current) => current && { ...current, conflict: result.conflict }), false;
      const same = area.current!.value === text;
      show({ ...result, dirty: !same }, true);
      if (!same) saver.later(`file:${tab}`, () => call("file_draft", { tab, text: area.current!.value }));
      return same;
    } catch (problem) {
      live.current.onError(problem);
      return false;
    }
  };
  const reload = async () => {
    await saver.flush();
    // Read first. A failed reload must leave the recoverable draft intact.
    const next = await call<TextFile>("file_reload", { tab });
    if (area.current && !saver.has(`file:${tab}`)) show(next);
  };

  useImperativeHandle(ref, () => ({
    save,
    focus: () => area.current?.focus(),
    // Another program may have written the file while this window was behind.
    async check() {
      if (!file || file.conflict || saver.has(`file:${tab}`)) return;
      const next = await call<TextFile>("file_load", { tab }).catch(() => null);
      const box = area.current;
      if (!next || !box || saver.has(`file:${tab}`)) return;
      if (next.conflict) return setFile({ ...file, conflict: next.conflict });
      if (next.dirty || next.text === box.value) return;
      const [start, end, scroll] = [box.selectionStart, box.selectionEnd, box.scrollTop];
      show(next);
      box.setSelectionRange(start, end);
      box.scrollTop = scroll;
    },
    find() {
      const box = area.current!;
      const chosen = box.value.slice(box.selectionStart, box.selectionEnd);
      if (chosen && !chosen.includes("\n")) setNeedle(chosen);
      setFinding(true);
      requestAnimationFrame(() => search.current?.select());
    },
  }));

  const find = (forward: boolean) => {
    const box = area.current!;
    const text = box.value.toLowerCase();
    const wanted = needle.toLowerCase();
    if (!wanted) return;
    let at = forward ? text.indexOf(wanted, box.selectionEnd) : box.selectionStart ? text.lastIndexOf(wanted, box.selectionStart - 1) : -1;
    if (at < 0) at = forward ? text.indexOf(wanted) : text.lastIndexOf(wanted);
    if (at < 0) return;
    box.setSelectionRange(at, at + wanted.length);
    // A text box only scrolls to its selection when it takes the focus.
    const from = document.activeElement as HTMLElement;
    box.blur();
    box.focus();
    from?.focus();
    measure();
  };
  // insertText keeps the change in the undo history of the box.
  const insert = (text: string) => (area.current!.focus(), document.execCommand("insertText", false, text));
  const replace = () => {
    const box = area.current!;
    if (needle && box.value.slice(box.selectionStart, box.selectionEnd).toLowerCase() === needle.toLowerCase()) insert(swap);
    find(true);
  };
  const replaceAll = () => {
    const box = area.current!;
    if (!needle) return;
    const next = box.value.replace(new RegExp(needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi"), () => swap);
    if (next === box.value) return;
    box.setSelectionRange(0, box.value.length);
    insert(next);
  };

  return (
    <div className={`file-view ${hidden ? "away" : ""}`} aria-hidden={hidden}>
      {finding && (
        <div className="find-bar" onKeyDown={(event) => event.key === "Escape" && (event.stopPropagation(), setFinding(false), area.current?.focus())}>
          <input ref={search} className="field" placeholder={t("Find")} aria-label={t("Find")} value={needle} onChange={(event) => setNeedle(event.target.value)} onKeyDown={(event) => event.key === "Enter" && (event.preventDefault(), find(!event.shiftKey))} />
          <button className="icon-button small" title={t("Previous")} onClick={() => find(false)}>
            <ChevronUp size={14} />
          </button>
          <button className="icon-button small" title={t("Next")} onClick={() => find(true)}>
            <ChevronDown size={14} />
          </button>
          <input className="field" placeholder={t("Replace")} aria-label={t("Replace")} value={swap} onChange={(event) => setSwap(event.target.value)} onKeyDown={(event) => event.key === "Enter" && (event.preventDefault(), replace())} />
          <button className="button small" onClick={replace}>
            {t("Replace")}
          </button>
          <button className="button small" title={t("Replace all")} onClick={replaceAll}>
            {t("All")}
          </button>
          <button className="icon-button small" title={t("Close")} onClick={() => (setFinding(false), area.current?.focus())}>
            <X size={14} />
          </button>
        </div>
      )}
      {file?.conflict && (
        <div className="notice" role="status">
          <span>{t(file.conflict === "changed" ? "This file changed outside Notes." : "This file is no longer on the disk. Its text is still here.")}</span>
          {file.conflict === "changed" && (
            <button className="button small" onClick={() => reload().catch(live.current.onError)}>
              {t("Load the file")}
            </button>
          )}
          <button className="button small" onClick={() => save(false, true)}>
            {t("Save mine")}
          </button>
        </div>
      )}
      {error ? (
        <div className="empty">
          <h2>{name}</h2>
          <p>{error}</p>
        </div>
      ) : (
        <textarea ref={area} spellCheck={false} aria-label={name} readOnly={!file} onInput={changed} onSelect={measure} onScroll={() => live.current.onSpot([area.current!.selectionStart, area.current!.selectionEnd], area.current!.scrollTop)} />
      )}
      <footer className="status-bar">
        <span>{t("Ln {line}, Col {column}", { line: place.line, column: place.column })}</span>
        <span>{many(place.length, "character")}</span>
        <span className="spacer" />
        <span>{file && (file.eol === "\r\n" ? "Windows (CRLF)" : "Unix (LF)")}</span>
        <span>{file?.encoding.toUpperCase().replace("UTF-8-SIG", "UTF-8 BOM")}</span>
      </footer>
    </div>
  );
});
