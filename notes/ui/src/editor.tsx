// The page of a note. It is typed on directly; the first line is the title.
import { forwardRef, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { FileText } from "lucide-react";
import type { Node, Slice } from "prosemirror-model";
import { EditorState, NodeSelection, TextSelection, type Command } from "prosemirror-state";
import { EditorView } from "prosemirror-view";
import { call, toBase64 } from "./bridge";
import { cleanHtml, currentStyle, insertBlocks, mentions, pasteLink, plugins, type Mention } from "./editing";
import { t } from "./i18n";
import { schema, toDoc } from "./schema";
import type { Attachment, Block, NoteDetail, NoteRow } from "./types";

export type EditorHandle = {
  run(command: Command): void;
  attach(files: Attachment[]): void;
  focus(): void;
  jump(blockIndex: number): void;
  cursor(): [number, number] | undefined;
  hasSelection(): boolean;
  linkAt(): string;
};

type Props = {
  note: NoteDetail;
  font: string;
  readOnly: boolean;
  cursor?: [number, number];
  focus: boolean;
  onChange(identifier: string, doc: Node): void;
  onCursor(style: Block["style"]): void;
  onOpenNote(identifier: string, newTab: boolean): void;
  onOpenTag(tag: string): void;
  onError(error: unknown): void;
};

// The undo history and the cursor of the notes seen lately, for coming back to them.
const states = new Map<string, { state: EditorState; blocks: Block[] | null }>();
/** What the storage confirmed last. A note changed from elsewhere gets a new page. */
export function settle(identifier: string, modified: number) {
  const known = states.get(identifier);
  if (known) (known as { modified?: number }).modified = modified;
}
export const forget = (identifier: string) => void states.delete(identifier);

function stateOf(note: NoteDetail): EditorState {
  const known = states.get(note.identifier) as { state: EditorState; modified?: number } | undefined;
  if (known && known.modified === note.modified) return known.state;
  return EditorState.create({ doc: toDoc(note.blocks), plugins });
}

function keep(identifier: string, state: EditorState, modified?: number) {
  const before = states.get(identifier) as { modified?: number } | undefined;
  states.delete(identifier);
  states.set(identifier, { state, blocks: null, modified: modified ?? before?.modified } as never);
  if (states.size > 30) states.delete(states.keys().next().value!);
}

function plainText(slice: Slice) {
  const lines: string[] = [];
  let number = 0;
  slice.content.forEach((node) => {
    const { kind, indent = 0, checked, start } = node.attrs;
    number = kind === "numbered" ? (number ? number + 1 : start || 1) : 0;
    const mark = kind === "numbered" ? `${number}. ` : kind === "checklist" ? `- [${checked ? "x" : " "}] ` : kind ? "- " : "";
    if (node.type === schema.nodes.table) node.forEach((row) => {
      const cells: string[] = [];
      row.forEach((cell) => void cells.push(cell.textContent));
      lines.push(cells.join("\t"));
    });
    else lines.push("    ".repeat(indent) + (slice.content.childCount > 1 ? mark : "") + (node.isText ? node.text : node.textBetween(0, node.content.size, "\n", (leaf) => (leaf.type === schema.nodes.hard_break ? "\n" : leaf.attrs.name || ""))));
  });
  return lines.join(slice.content.firstChild?.isInline ? "" : "\n");
}

export const Editor = forwardRef<EditorHandle, Props>(function Editor(props, ref) {
  const { note, font, readOnly } = props;
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const live = useRef(props);
  live.current = props;
  const [mention, setMention] = useState<{ at: Mention; left: number; top: number } | null>(null);
  const picker = useRef<PickerHandle>(null);

  const addFiles = async (files: Iterable<File>, at?: number) => {
    try {
      const added: Attachment[] = [];
      for (const file of files) added.push(await call<Attachment>("attach", { name: file.name || "image.png", mime: file.type || null, data: await toBase64(file) }));
      put(added, at);
    } catch (error) {
      live.current.onError(error);
    }
  };
  const put = (files: Attachment[], at?: number) => {
    if (!files.length || !view.current) return;
    const blocks = files.map((file) => (file.mime.startsWith("image/") ? schema.nodes.image.create({ file: file.id, name: file.name }) : schema.nodes.file.create({ file: file.id, name: file.name, mime: file.mime, size: file.size })));
    view.current.dispatch(insertBlocks(view.current.state.tr, blocks, 0, at));
    view.current.focus();
  };

  useLayoutEffect(() => {
    const editor: EditorView = new EditorView(host.current!, {
      state: stateOf(live.current.note),
      editable: () => !live.current.readOnly,
      attributes: { class: "page", spellcheck: "true", role: "textbox", "aria-multiline": "true" },
      clipboardTextSerializer: plainText,
      transformPastedHTML: cleanHtml,
      dispatchTransaction(tr) {
        const state = editor.state.apply(tr);
        editor.updateState(state);
        const identifier = live.current.note.identifier;
        keep(identifier, state);
        if (tr.docChanged) live.current.onChange(identifier, state.doc);
        live.current.onCursor(currentStyle(state));
        const at = mentions.getState(state);
        const point = at && editor.coordsAtPos(at.from);
        setMention(at && point ? { at, left: point.left, top: point.bottom + 6 } : null);
      },
      handleKeyDown: (_, event) => !!mentions.getState(editor.state) && !!picker.current?.key(event),
      handlePaste(_, event) {
        const data = event.clipboardData;
        if (!data) return false;
        const files = [...data.files];
        // A picture copied in a browser also comes as HTML that points to the network; the picture itself is better.
        if (files.length && !data.getData("text/plain").trim()) return void addFiles(files), true;
        const text = data.getData("text/plain");
        if (pasteLink(editor, text)) return true;
        if (!data.types.length) return void call("clipboard_image").then((file) => file && put([file])).catch(live.current.onError), true;
        return false;
      },
      handleDrop(_, event) {
        const files = [...(event.dataTransfer?.files || [])];
        const at = editor.posAtCoords({ left: event.clientX, top: event.clientY })?.pos;
        if (files.length) return void addFiles(files, at), true;
        const paths = droppedPaths(event.dataTransfer);
        if (!paths.length) return false;
        void Promise.all(paths.map((path) => attachPath(path))).then((added) => put(added, at)).catch(live.current.onError);
        return true;
      },
      handleClickOn(_, pos, node, nodePos, event, direct) {
        const target = event.target as HTMLElement;
        if (direct && target.closest(".check") && !live.current.readOnly) {
          editor.dispatch(editor.state.tr.setNodeMarkup(nodePos, null, { ...node.attrs, checked: !node.attrs.checked }));
          return true;
        }
        return false;
      },
      handleDoubleClickOn(_, _pos, node) {
        if (!node.attrs.file) return false;
        call("open_attachment", { identifier: node.attrs.file }).catch(live.current.onError);
        return true;
      },
      handleDOMEvents: {
        click(_, event) {
          const target = event.target as HTMLElement;
          const place = target.closest<HTMLElement>("[data-url], [data-tag]");
          if (!place) return false;
          event.preventDefault();
          if (!editor.state.selection.empty) return false;
          const { url, tag } = place.dataset;
          if (tag) live.current.onOpenTag(tag);
          else if (url!.startsWith("note:")) live.current.onOpenNote(url!.slice(5), event.ctrlKey);
          else call("open_link", { url }).catch(live.current.onError);
          return true;
        },
      },
    });
    view.current = editor;
    return () => {
      view.current = null;
      editor.destroy();
    };
  }, []);

  // Another note, or this one changed by something other than the keyboard.
  const shown = useRef<string>("");
  useLayoutEffect(() => {
    const editor = view.current!;
    const state = stateOf(note);
    const fresh = shown.current !== note.identifier;
    shown.current = note.identifier;
    if (state !== editor.state) editor.updateState(state);
    keep(note.identifier, state, note.modified);
    if (!fresh) return;
    setMention(null);
    live.current.onCursor(currentStyle(state));
    const { cursor, focus } = live.current;
    if (cursor) {
      const size = state.doc.content.size;
      const at = (position: number) => state.doc.resolve(Math.min(size, Math.max(0, position)));
      editor.dispatch(state.tr.setSelection(TextSelection.between(at(cursor[0]), at(cursor[1]))));
    }
    if (focus) editor.focus();
  }, [note]);

  useEffect(() => void view.current?.setProps({}), [readOnly]);

  useImperativeHandle(ref, () => ({
    run(command) {
      command(view.current!.state, view.current!.dispatch, view.current!);
      view.current!.focus();
    },
    attach: (files) => put(files),
    focus: () => view.current?.focus(),
    jump(blockIndex) {
      const { doc } = view.current!.state;
      let pos = 0;
      for (let index = 0; index < blockIndex; index++) pos += doc.child(index).nodeSize;
      (view.current!.nodeDOM(pos) as HTMLElement).scrollIntoView({ behavior: "smooth", block: "start" });
    },
    cursor: () => (view.current ? [view.current.state.selection.anchor, view.current.state.selection.head] : undefined),
    hasSelection: () => !view.current!.state.selection.empty && !(view.current!.state.selection instanceof NodeSelection),
    linkAt: () => view.current!.state.selection.$from.marksAcross(view.current!.state.selection.$to)?.find((mark) => mark.type === schema.marks.link)?.attrs.href || "",
  }));

  const choose = (row: NoteRow) => {
    const editor = view.current!;
    const at = mentions.getState(editor.state);
    if (!at) return;
    const link = schema.text(row.title || t("New Note"), [schema.marks.link.create({ href: `note:${row.identifier}` })]);
    editor.dispatch(editor.state.tr.replaceWith(at.from, at.to, [link, schema.text(" ")]));
    editor.focus();
  };

  return (
    <div className={`paper font-${font}`} style={{ "--untitled": JSON.stringify(t("New Note")) } as CSSProperties}>
      <div ref={host} />
      {mention && <NotePicker ref={picker} query={mention.at!.query} exclude={note.identifier} left={mention.left} top={mention.top} onChoose={choose} onClose={() => view.current?.dispatch(view.current.state.tr.setMeta(mentions, "close"))} />}
    </div>
  );
});

export const attachPath = (path: string) => call<Attachment>("attach", { name: path.split("/").pop(), path });

export function droppedPaths(data: DataTransfer | null) {
  return (data?.getData("text/uri-list") || "")
    .split(/\r?\n/)
    .filter((line) => line.startsWith("file:///"))
    .map((line) => decodeURIComponent(line.slice(7)));
}

type PickerHandle = { key(event: KeyboardEvent): boolean };

const NotePicker = forwardRef<PickerHandle, { query: string; exclude: string; left: number; top: number; onChoose(row: NoteRow): void; onClose(): void }>(function NotePicker({ query, exclude, left, top, onChoose, onClose }, ref) {
  const [rows, setRows] = useState<NoteRow[]>([]);
  const [active, setActive] = useState(0);
  useEffect(() => {
    let live = true;
    call<NoteRow[]>("mentions", { query })
      .then((found) => live && (setRows(found.filter((row) => row.identifier !== exclude).slice(0, 7)), setActive(0)))
      .catch(() => {});
    return () => void (live = false);
  }, [query, exclude]);
  useImperativeHandle(ref, () => ({
    key(event) {
      if (event.key === "Escape") return onClose(), true;
      if (!rows.length) return false;
      if (event.key === "ArrowDown" || event.key === "ArrowUp") return setActive((index) => (index + (event.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length), true;
      if (event.key === "Enter" || event.key === "Tab") return onChoose(rows[active]), true;
      return false;
    },
  }));
  if (!rows.length) return null;
  return (
    <ul className="suggestions note-picker" role="listbox" style={{ left: Math.min(left, window.innerWidth - 300), top: Math.min(top, window.innerHeight - 40 - rows.length * 31) }}>
      {rows.map((row, index) => (
        <li key={row.identifier} role="option" aria-selected={index === active} className={`suggestion ${index === active ? "active" : ""}`} onMouseEnter={() => setActive(index)} onMouseDown={(event) => (event.preventDefault(), onChoose(row))}>
          <FileText size={13} className="gold" />
          <span className="picker-title">{row.title || t("New Note")}</span>
          <span className="suggestion-detail">{row.folder}</span>
        </li>
      ))}
    </ul>
  );
});
