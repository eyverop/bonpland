// Notes: the interface of NotesCTL (MIT, Federico Viticci) over local files, with tabs that survive closing.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  Bold,
  ClipboardCopy,
  CircleCheck,
  Command as CommandIcon,
  Download,
  FileInput,
  FileText,
  FolderInput,
  FolderPlus,
  FolderCog,
  Hash,
  Highlighter,
  Italic,
  LayoutGrid,
  LayoutList,
  Link as LinkIcon,
  List,
  MoreHorizontal,
  PanelRight,
  Paperclip,
  Pencil,
  PenTool,
  Search,
  Share,
  PenSquare,
  Pin,
  PinOff,
  Plus,
  Settings as SettingsIcon,
  SquareArrowOutUpRight,
  Strikethrough,
  Table,
  Trash2,
  Underline,
  Undo2,
  X,
} from "lucide-react";
import { toggleMark } from "prosemirror-commands";
import type { Node } from "prosemirror-model";
import type { Command as EditorCommand } from "prosemirror-state";
import { addColumnAfter, addRowAfter, deleteColumn, deleteRow, deleteTable } from "prosemirror-tables";
import { call, listen } from "./bridge";
import { Drawing } from "./drawing";
import { insertTable, setStyle } from "./editing";
import { attachPath, Editor, forget, settle, type EditorHandle } from "./editor";
import { longDate } from "./format";
import { locale, many, setLanguage, t } from "./i18n";
import { Inspector } from "./inspector";
import { Library } from "./library";
import { NoteList } from "./list";
import { markdownToBlocks } from "./markdown";
import { Palette, type Command } from "./palette";
import { isStructured, type Vocabulary } from "./query";
import { Saver } from "./saver";
import { LINK, schema, toBlocks } from "./schema";
import { SearchField, type SearchHandle } from "./search";
import { AskSheet, FolderPicker, SettingsSheet, TagSheet, TemplatePicker, TextSheet } from "./sheets";
import { Sidebar } from "./sidebar";
import { Strip } from "./strip";
import { FileView, type FileHandle } from "./textfile";
import type { About, Attachment, Block, Bootstrap, Folder, NoteDetail, NotePage, NoteRow, Place, SavedSearch, Session, Settings, Sort, Tab, TextFile, View } from "./types";
import { welcome } from "./welcome";
import "./style.css";
import "./golden.css"; // the Golden Gate look, over the structure of style.css

type Start = {
  new: boolean;
  settings: Partial<Settings>;
  session: Session | null;
  saved: SavedSearch[];
  templates: string[];
  bootstrap: Bootstrap;
  language: string;
  dark: boolean;
  insets: { left: number; right: number };
};

const DEFAULT_SETTINGS: Settings = { defaultFolder: 1, listStyle: "list", density: "comfortable", noteFont: "system", showThumbnails: true, theme: "system" };

type Panel =
  | { kind: "palette" | "settings" | "empty" | "drawing" }
  | { kind: "move" | "export" | "erase"; notes: NoteRow[] }
  | { kind: "tags" }
  | { kind: "folder"; parent: number | null }
  | { kind: "smart"; folder?: Folder; query?: string }
  | { kind: "rename" | "move-folder" | "delete-folder"; folder: Folder }
  | { kind: "save-search"; query: string }
  | { kind: "link"; href: string }
  | { kind: "close-file"; tab: Tab };

type MenuItem = { label: string; icon: ReactNode; run(): void; danger?: boolean } | "line";
type Menu = { x: number; y: number; items: MenuItem[] };
type ListState = { key: string; rows: NoteRow[]; next: number | null; total: number; error: string | null };
type Toast = { text: string; action?: { label: string; run(): void } };

const TITLES: Partial<Record<View["kind"], string>> = { library: "Library", all: "All Notes", pinned: "Pinned", today: "Edited Today", week: "This Week", checklists: "Checklists", attachments: "Attachments", deleted: "Recently Deleted", search: "Search" };

function viewTitle(view: View, data: Bootstrap) {
  if (view.kind === "folder") return data.folders.find((item) => item.id === view.folderId)?.name || t("Folder");
  if (view.kind === "tag") return "#" + view.tag;
  if (view.kind !== "day") return t(TITLES[view.kind]!);
  const [y, m, d] = view.day.split("-").map(Number);
  // The count beside the title says "created" or "edited", so the title stays short.
  return new Date(y, m - 1, d).toLocaleDateString(locale, { month: "short", day: "numeric", year: y === new Date().getFullYear() ? undefined : "numeric" });
}

function listRequest({ kind, ...rest }: View) {
  return { view: kind, ...rest };
}

const message = (error: unknown) => t(error instanceof Error ? error.message : String(error));
const noteTab = (place: Place): Tab => ({ id: crypto.randomUUID(), places: [place], at: 0 });
const placeOf = (tab: Tab) => tab.places[tab.at];

function App({ start }: { start: Start }) {
  const [data, setData] = useState(start.bootstrap);
  const [settings, setSettings] = useState<Settings>({ ...DEFAULT_SETTINGS, ...start.settings });
  const [saved, setSaved] = useState(start.saved);
  const [tabs, setTabs] = useState<Tab[]>(start.session!.tabs);
  const [activeId, setActiveId] = useState(start.session!.active);
  const [sidebar, setSidebar] = useState(start.session!.sidebar);
  const [inspector, setInspector] = useState(start.session!.inspector);
  const [sort, setSort] = useState<Sort>(start.session!.sort);
  const [insets, setInsets] = useState(start.insets);
  const [dark, setDark] = useState(start.dark);
  const [search, setSearch] = useState("");
  const [list, setList] = useState<ListState>({ key: "", rows: [], next: null, total: 0, error: null });
  const [library, setLibrary] = useState<{ pinned: NoteRow[] | null; recent: NoteRow[] | null; checklists: NoteRow[] | null }>({ pinned: null, recent: null, checklists: null });
  const [notes, setNotes] = useState<Map<string, NoteDetail>>(() => new Map());
  const [problem, setProblem] = useState<{ note: string; text: string } | null>(null);
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [panel, setPanel] = useState<Panel | null>(null);
  const [menu, setMenu] = useState<Menu | null>(null);
  const [format, setFormat] = useState<{ x: number; y: number } | null>(null);
  const [style, setCurrentStyle] = useState<Block["style"]>("title");
  const [toast, setToast] = useState<Toast | null>(null);
  const [unsaved, setUnsaved] = useState<string | null>(null);
  const [drag, setDrag] = useState<{ notes: NoteRow[]; x: number; y: number; over: number | null } | null>(null);

  const active = tabs.find((tab) => tab.id === activeId) || tabs[0];
  const { view, note: current } = placeOf(active);
  const note = current ? notes.get(current) || null : null;
  const listKey = JSON.stringify([view, sort]);

  const searchRef = useRef<SearchHandle>(null);
  const editor = useRef<EditorHandle>(null);
  const files = useRef(new Map<string, FileHandle>());
  const scroller = useRef<HTMLDivElement>(null);
  const docs = useRef(new Map<string, Node>());
  const spots = useRef(new Map(start.session!.tabs.map((tab) => [tab.id, { cursor: tab.cursor, scroll: tab.scroll }])));
  const closed = useRef<{ tab: Tab; at: number }[]>([]);
  const wantsFocus = useRef(true);
  const dragged = useRef(false);
  const anchor = useRef<string | null>(null);
  const requests = useRef(0);
  const live = useRef({ tabs, activeId: active.id, sidebar, inspector, sort, view, list, listKey });
  live.current = { tabs, activeId: active.id, sidebar, inspector, sort, view, list, listKey };

  const [saver] = useState(() => new Saver((error) => (setUnsaved(error ? message(error) : null), error || (warned.current = false))));
  const warned = useRef(false);

  const say = useCallback((text: string, action?: Toast["action"]) => {
    const next = { text, action };
    setToast(next);
    setTimeout(() => setToast((value) => (value === next ? null : value)), action ? 7000 : 3200);
  }, []);
  const fail = useCallback((error: unknown) => say(message(error)), [say]);

  // --- What is remembered --------------------------------------------------

  const saveSession = useCallback(() => {
    saver.later("session", () => {
      const { tabs, activeId, sidebar, inspector, sort } = live.current;
      const session: Session = { tabs: tabs.map((tab) => ({ ...tab, places: tab.places.slice(-50), at: Math.max(0, tab.at - Math.max(0, tab.places.length - 50)), ...spots.current.get(tab.id) })), active: activeId, sidebar, inspector, sort };
      return call("session", { session });
    });
  }, [saver]);
  useEffect(saveSession, [tabs, activeId, sidebar, inspector, sort, saveSession]);

  const remember = (patch: { cursor?: [number, number]; scroll?: number }, tab = live.current.activeId) => {
    spots.current.set(tab, { ...(spots.current.get(tab) as { cursor?: [number, number]; scroll?: number }), ...patch } as never);
    saveSession();
  };

  // --- Loading ---------------------------------------------------------------

  const loadList = useCallback(async (append = false) => {
    const { view, sort, list, listKey } = live.current;
    const request = ++requests.current;
    const same = list.key === listKey;
    try {
      const page = await call<NotePage>("list", { ...listRequest(view), sort, limit: append ? 80 : Math.max(80, same ? list.rows.length : 0), cursor: append ? list.next : 0 });
      if (request !== requests.current) return;
      setList({ key: listKey, rows: append ? [...list.rows, ...page.items] : page.items, next: page.nextCursor, total: page.total, error: null });
    } catch (error) {
      if (request === requests.current) setList({ key: listKey, rows: [], next: null, total: 0, error: message(error) });
    }
  }, []);

  const loadLibrary = useCallback(async () => {
    const [pinned, recent, checklists] = await Promise.all([
      call<NotePage>("list", { view: "pinned", limit: 12 }),
      call<NotePage>("list", { view: "recent", limit: 8 }),
      call<NotePage>("list", { view: "search", query: "checklist:open", limit: 8 }),
    ]);
    setLibrary({ pinned: pinned.items, recent: recent.items, checklists: checklists.items });
  }, []);

  const loadView = useCallback(() => (live.current.view.kind === "library" ? loadLibrary().catch(fail) : loadList()), [loadLibrary, loadList, fail]);
  useEffect(() => void (active.file || loadView()), [listKey, !!active.file]);

  const refresh = useCallback(async () => {
    await Promise.all([call<Bootstrap>("bootstrap").then(setData).catch(fail), loadView()]);
  }, [loadView, fail]);
  const soon = useRef<ReturnType<typeof setTimeout>>(undefined);
  const refreshSoon = useCallback(() => {
    clearTimeout(soon.current);
    soon.current = setTimeout(refresh, 350);
  }, [refresh]);

  const put = useCallback((detail: NoteDetail) => setNotes((map) => new Map(map).set(detail.identifier, detail)), []);
  useEffect(() => {
    if (!current || notes.has(current)) return;
    call<NoteDetail>("detail", { identifier: current })
      .then(put)
      .catch((error) => setProblem({ note: current, text: message(error) }));
  }, [current, notes, put]);

  // --- Tabs and places ---------------------------------------------------------

  const changeTab = (id: string, change: (tab: Tab) => Tab) => setTabs((all) => all.map((tab) => (tab.id === id ? change(tab) : tab)));

  const addTab = (tab: Tab) => {
    setTabs((all) => {
      const at = all.findIndex((item) => item.id === live.current.activeId);
      return [...all.slice(0, at + 1), tab, ...all.slice(at + 1)];
    });
    setActiveId(tab.id);
  };

  const go = (next: Partial<Place>, event?: { ctrlKey: boolean; button: number } | boolean) => {
    const place = { ...placeOf(active), ...next };
    if (event === true || (event && (event.ctrlKey || event.button === 1))) return addTab(noteTab(place));
    // From a text file, the notes open beside it.
    if (active.file) {
      const other = tabs.find((tab) => !tab.file);
      if (!other) return addTab(noteTab(place));
      setActiveId(other.id);
      return move(other, place);
    }
    move(active, place);
  };
  const move = (tab: Tab, place: Place) => {
    if (JSON.stringify(placeOf(tab)) === JSON.stringify(place)) return;
    if (placeOf(tab).note !== place.note) spots.current.delete(tab.id);
    changeTab(tab.id, (tab) => ({ ...tab, places: [...tab.places.slice(0, tab.at + 1), place], at: tab.at + 1 }));
  };
  const step = (by: number) => {
    const at = active.at + by;
    if (active.file || !active.places[at]) return;
    if (active.places[at].note !== current) spots.current.delete(active.id);
    changeTab(active.id, (tab) => ({ ...tab, at }));
  };
  const select = (next: View, event?: React.MouseEvent) => {
    setSelected(new Set());
    go({ view: next, ...(settings.listStyle === "gallery" && { note: null }) }, event);
  };
  useEffect(() => setSearch(view.kind === "search" ? view.query : ""), [view]);

  const activate = (id: string) => {
    if (id === live.current.activeId) return;
    wantsFocus.current = true;
    setSelected(new Set());
    setActiveId(id);
  };

  const removeTabs = (ids: string[]) => {
    const { tabs, activeId } = live.current;
    const left = tabs.filter((tab) => !ids.includes(tab.id));
    for (const id of ids) {
      const at = tabs.findIndex((tab) => tab.id === id);
      closed.current.push({ tab: { ...tabs[at], ...spots.current.get(id) }, at });
      files.current.delete(id);
    }
    if (!left.length) {
      // The last tab closes the window; the next one starts in the library.
      const fresh = noteTab({ view: { kind: "library" }, note: null });
      setTabs([fresh]);
      setActiveId(fresh.id);
      return void setTimeout(leave, 30);
    }
    if (ids.includes(activeId)) {
      const at = tabs.findIndex((tab) => tab.id === activeId);
      setActiveId((tabs.slice(at + 1).find((tab) => left.includes(tab)) || left[left.length - 1]).id);
      wantsFocus.current = true;
    }
    setTabs(left);
    saver.later("files", () => call("file_close", { keep: live.current.tabs.filter((tab) => tab.file).map((tab) => tab.id) }));
  };
  const closeTab = (id: string) => {
    const tab = tabs.find((item) => item.id === id)!;
    if (!tab.file?.dirty) return removeTabs([id]);
    setActiveId(id);
    setPanel({ kind: "close-file", tab });
  };
  const reopen = async () => {
    const last = closed.current.pop();
    if (!last) return;
    const { tab, at } = last;
    if (tab.file) return openFile(tab.file.path);
    spots.current.set(tab.id, { cursor: tab.cursor, scroll: tab.scroll });
    setTabs((all) => [...all.slice(0, at), tab, ...all.slice(at)]);
    setActiveId(tab.id);
  };
  const leave = async () => {
    await saver.flush();
    // What could not be written stays on the screen; closing again gives it up.
    if (saver.failed && !warned.current) {
      warned.current = true;
      return call("stay");
    }
    await call("closed");
  };

  const openFile = async (path: string) => {
    const open = live.current.tabs.find((tab) => tab.file?.path === path);
    if (open) return activate(open.id);
    const id = crypto.randomUUID();
    try {
      const file = await call<TextFile>("file_open", { tab: id, path });
      addTab({ id, places: [{ view: { kind: "library" }, note: null }], at: 0, file: { path: file.path, name: file.name, dirty: false } });
    } catch (error) {
      fail(error);
    }
  };
  const openFiles = async (paths?: string[] | null) => {
    for (const path of paths || (await call<string[]>("choose_open", { title: t("Open a text file…") }).catch(() => []))) await openFile(path);
  };

  // A new note nobody wrote in does not stay behind when it is left.
  const shown = useRef(new Set<string>());
  useEffect(() => {
    const now = new Set(tabs.map((tab) => placeOf(tab).note).filter((id): id is string => !!id));
    const left = [...shown.current].filter((id) => !now.has(id));
    shown.current = now;
    if (left.length)
      void saver.flush().then(async () => {
        for (const id of left) if (await call<boolean>("discard", { identifier: id }).catch(() => false)) drop([id]), refreshSoon();
      });
  }, [tabs]);

  /** Notes that are no longer there leave every tab. */
  const drop = (ids: string[]) => {
    for (const id of ids) forget(id), docs.current.delete(id), saver.drop(`note:${id}`);
    setNotes((map) => new Map([...map].filter(([id]) => !ids.includes(id))));
    clear(ids);
  };
  const clear = (ids: string[]) =>
    setTabs((all) => all.map((tab) => (tab.places.some((place) => ids.includes(place.note!)) ? { ...tab, places: tab.places.map((place) => (ids.includes(place.note!) ? { ...place, note: null } : place)) } : tab)));

  // --- Writing -------------------------------------------------------------------

  const onChange = useCallback(
    (identifier: string, doc: Node) => {
      docs.current.set(identifier, doc);
      saver.later(`note:${identifier}`, async () => {
        const blocks = toBlocks(docs.current.get(identifier)!);
        const about = await call<About>("save", { identifier, blocks });
        settle(identifier, about.modified);
        put({ ...about, blocks });
        setList((state) => ({ ...state, rows: state.rows.map((row) => (row.identifier === identifier ? about : row)) }));
        refreshSoon();
      });
    },
    [saver, put, refreshSoon],
  );

  const newNote = async (newTab = false) => {
    if (!newTab && !active.file && note && !note.title && !note.bodyPreview && !note.attachmentCount && !saver.has(`note:${note.identifier}`)) return editor.current?.focus();
    const folder = view.kind === "folder" ? data.folders.find((item) => item.id === view.folderId && item.kind === "folder") : undefined;
    try {
      const created = await call<NoteDetail>("create", { folder: folder?.id || settings.defaultFolder });
      put(created);
      wantsFocus.current = true;
      setSelected(new Set());
      go({ view: folder || ["all", "today", "week"].includes(view.kind) ? view : { kind: "all" }, note: created.identifier }, newTab);
      refreshSoon();
    } catch (error) {
      fail(error);
    }
  };

  /** Asks the storage for a change, once everything typed is in it, and shows the result. */
  const change = async (run: () => Promise<unknown>) => {
    try {
      await saver.flush();
      await run();
      await refresh();
    } catch (error) {
      fail(error);
    }
  };
  const reload = (ids: string[]) => Promise.all(ids.filter((id) => notes.has(id)).map((id) => call<NoteDetail>("detail", { identifier: id }).then(put)));

  const trash = (rows: NoteRow[]) => {
    if (!rows.length) return;
    if (view.kind === "deleted") return setPanel({ kind: "erase", notes: rows });
    const ids = rows.map((row) => row.identifier);
    // The next note takes its place, as in Apple Notes.
    const at = list.rows.findIndex((row) => row.identifier === ids[0]);
    const next = list.rows.slice(at).find((row) => !ids.includes(row.identifier)) || list.rows.slice(0, Math.max(0, at)).pop();
    void change(async () => {
      await call("trash", { identifiers: ids });
      if (current && ids.includes(current) && next && settings.listStyle === "list") changeTab(active.id, (tab) => ({ ...tab, places: tab.places.map((place, index) => (index === tab.at ? { ...place, note: next.identifier } : place)) }));
      clear(ids);
      setSelected(new Set());
      say(ids.length === 1 ? t("Note deleted.") : t("{n} notes deleted.", { n: ids.length }), {
        label: t("Undo"),
        run: () => change(async () => (await call("restore", { identifiers: ids }), await reload(ids), ids.length === 1 && go({ note: ids[0] }))),
      });
    });
  };
  const restore = (rows: NoteRow[]) => change(async () => (await call("restore", { identifiers: rows.map((row) => row.identifier) }), await reload(rows.map((row) => row.identifier))));
  const erase = (rows: NoteRow[] | null) =>
    change(async () => {
      const ids = (rows || list.rows).map((row) => row.identifier);
      await call("erase", { identifiers: rows && ids });
      setPanel(null);
      setSelected(new Set());
      drop(ids);
    });
  const togglePin = (row: NoteRow) => change(async () => (await call("pin", { identifier: row.identifier, pinned: !row.pinned }), await reload([row.identifier])));
  const moveNotes = (rows: NoteRow[], folder: Folder) =>
    change(async () => {
      const ids = rows.map((row) => row.identifier);
      await call("move", { identifiers: ids, folder: folder.id });
      setSelected(new Set());
      await reload(ids);
      say(t("Moved to {name}.", { name: folder.name }));
    });
  const exportNotes = (rows: NoteRow[], format: "markdown" | "html", template: string | null = null) =>
    change(async () => say(t("Saved {name} to Downloads.", { name: await call<string>("export", { identifiers: rows.map((row) => row.identifier), format, template }) })));
  const copyMarkdown = (rows: NoteRow[]) => change(async () => (await call("copy", { text: await call<string>("markdown", { identifiers: rows.map((row) => row.identifier) }) }), say(t("Copied."))));
  const saveAttachment = (file: Attachment) => change(async () => say(t("Saved {name} to Downloads.", { name: await call<string>("save_attachment", { identifier: file.id }) })));
  const attachFiles = async () => {
    try {
      editor.current?.attach(await Promise.all((await call<string[]>("choose_open", { title: t("Attach a file") })).map(attachPath)));
    } catch (error) {
      fail(error);
    }
  };
  const importMarkdown = () =>
    change(async () => {
      let last = "";
      for (const path of await call<string[]>("choose_open", { title: t("Import Markdown…") })) {
        const { name, text } = await call<{ name: string; text: string }>("read_text", { path });
        const created = await call<NoteDetail>("create", { folder: view.kind === "folder" ? view.folderId : settings.defaultFolder, blocks: markdownToBlocks(text, name) });
        put(created);
        last = created.identifier;
      }
      if (last) go({ view: view.kind === "folder" ? view : { kind: "all" }, note: last });
    });

  const updateSetting = (patch: Partial<Settings>) => {
    const next = { ...settings, ...patch };
    setSettings(next);
    saver.later("settings", () => call("settings", { settings: next }));
  };

  // --- Choosing notes ----------------------------------------------------------------

  const openRow = (target: NoteRow, event: React.MouseEvent) => {
    if (dragged.current) return;
    if (event.button === 1) return go({ note: target.identifier }, event);
    if (event.ctrlKey) {
      setSelected((set) => {
        const next = new Set(set.size ? set : current ? [current] : []);
        next.has(target.identifier) ? next.delete(target.identifier) : next.add(target.identifier);
        return next;
      });
      return void (anchor.current = target.identifier);
    }
    if (event.shiftKey) {
      const ids = list.rows.map((item) => item.identifier);
      const [a, b] = [ids.indexOf(anchor.current || current || ""), ids.indexOf(target.identifier)].sort((x, y) => x - y);
      if (a >= 0) return setSelected(new Set(ids.slice(a, b + 1)));
    }
    anchor.current = target.identifier;
    setSelected(new Set());
    go({ note: target.identifier });
  };
  const chosen = (): NoteRow[] => {
    if (selected.size) return list.rows.filter((row) => selected.has(row.identifier));
    const row = note || list.rows.find((item) => item.identifier === current);
    return row ? [row] : [];
  };

  // Notes move by dragging rows onto a folder of the sidebar.
  const startDrag = (target: NoteRow, event: React.PointerEvent) => {
    const origin = { x: event.clientX, y: event.clientY };
    const rows = selected.has(target.identifier) && selected.size > 1 ? chosen() : [target];
    let moving = false;
    const folderAt = (x: number, y: number) => Number(document.elementFromPoint(x, y)?.closest("[data-drop-folder]")?.getAttribute("data-drop-folder")) || null;
    const move = (next: PointerEvent) => {
      if (!moving && Math.hypot(next.clientX - origin.x, next.clientY - origin.y) < 6) return;
      moving = dragged.current = true;
      setDrag({ notes: rows, x: next.clientX, y: next.clientY, over: folderAt(next.clientX, next.clientY) });
    };
    const end = (next: PointerEvent) => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
      setDrag(null);
      if (!moving) return;
      // The click that follows a drag must not open the row.
      setTimeout(() => (dragged.current = false), 0);
      const folder = next.type === "pointerup" ? data.folders.find((item) => item.id === folderAt(next.clientX, next.clientY)) : undefined;
      const moved = rows.filter((row) => row.folderId !== folder?.id || row.deleted);
      if (folder && moved.length) moveNotes(moved, folder);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
  };

  // --- Menus ---------------------------------------------------------------------------

  const openMenu = (event: React.MouseEvent, items: MenuItem[], at?: { x: number; y: number }) => {
    event.preventDefault();
    event.stopPropagation();
    setFormat(null);
    setMenu({ x: at?.x ?? event.clientX, y: at?.y ?? event.clientY, items });
  };
  const below = (event: React.MouseEvent, width = 224) => {
    const box = event.currentTarget.getBoundingClientRect();
    return { x: Math.max(8, box.right - width), y: box.bottom + 6 };
  };
  const noteMenu = (rows: NoteRow[]): MenuItem[] => {
    const [row] = rows;
    const single = rows.length === 1;
    if (row.deleted) return [{ label: t("Restore"), icon: <Undo2 size={14} />, run: () => restore(rows) }, "line", { label: t("Delete Permanently"), icon: <Trash2 size={14} />, danger: true, run: () => setPanel({ kind: "erase", notes: rows }) }];
    return [
      ...(single
        ? [
            { label: t("Open in new tab"), icon: <SquareArrowOutUpRight size={14} />, run: () => go({ note: row.identifier }, true) },
            { label: row.pinned ? t("Unpin") : t("Pin"), icon: row.pinned ? <PinOff size={14} /> : <Pin size={14} />, run: () => togglePin(row) },
            { label: t("Tags…"), icon: <Hash size={14} />, run: () => (go({ note: row.identifier }), setPanel({ kind: "tags" })) },
          ]
        : []),
      { label: t("Move to…"), icon: <FolderInput size={14} />, run: () => setPanel({ kind: "move", notes: rows }) },
      "line",
      { label: t("Copy as Markdown"), icon: <ClipboardCopy size={14} />, run: () => copyMarkdown(rows) },
      { label: t("Export as Markdown…"), icon: <Download size={14} />, run: () => setPanel({ kind: "export", notes: rows }) },
      { label: t("Export as HTML"), icon: <Download size={14} />, run: () => exportNotes(rows, "html") },
      "line",
      { label: t("Delete"), icon: <Trash2 size={14} />, danger: true, run: () => trash(rows) },
    ];
  };
  const folderMenu = (folder: Folder): MenuItem[] => [
    ...(folder.kind === "smart"
      ? [{ label: t("Edit…"), icon: <Pencil size={14} />, run: () => setPanel({ kind: "smart", folder }) }]
      : [
          { label: t("New folder inside"), icon: <FolderPlus size={14} />, run: () => setPanel({ kind: "folder", parent: folder.id }) },
          { label: t("Rename…"), icon: <Pencil size={14} />, run: () => setPanel({ kind: "rename", folder }) },
        ]),
    ...(folder.id === 1
      ? []
      : ([
          ...(folder.kind === "folder" ? [{ label: t("Move to…"), icon: <FolderInput size={14} />, run: () => setPanel({ kind: "move-folder", folder }) }] : []),
          "line",
          { label: t("Delete"), icon: <Trash2 size={14} />, danger: true, run: () => (folder.kind === "smart" ? removeFolder(folder) : setPanel({ kind: "delete-folder", folder })) },
        ] as MenuItem[])),
  ];
  const removeFolder = (folder: Folder) =>
    change(async () => {
      await call("folder_delete", { id: folder.id });
      setPanel(null);
      setTabs((all) => all.map((tab) => ({ ...tab, places: tab.places.map((place) => (place.view.kind === "folder" && place.view.folderId === folder.id ? { ...place, view: { kind: "all" } } : place)) })));
      const gone = [...notes.values()].filter((item) => item.folderId !== 1).map((item) => item.identifier);
      await reload(gone);
    });

  // --- Commands: from the keyboard, the palette and the menu of the application ---------------

  const file = () => files.current.get(active.id);
  const zoom = (by: number) => call("zoom", { by }).catch(() => {});
  const cycle = (by: number) => activate(tabs[(tabs.indexOf(active) + by + tabs.length) % tabs.length].id);
  const run = (id: string) => {
    switch (id) {
      case "new-note": return void newNote();
      case "new-tab": return void newNote(true);
      case "new-folder": return setPanel({ kind: "folder", parent: null });
      case "new-smart": return setPanel({ kind: "smart" });
      case "open": return void openFiles();
      case "import": return void importMarkdown();
      case "copy-markdown": return note && !active.file ? void copyMarkdown([note]) : undefined;
      case "save": return active.file ? void file()?.save(false) : say(t("Notes save themselves as you type."));
      case "save-as": return active.file ? void file()?.save(true) : note ? setPanel({ kind: "export", notes: [note] }) : undefined;
      case "close-tab": return closeTab(active.id);
      case "reopen-tab": return void reopen();
      case "next-tab": return cycle(1);
      case "previous-tab": return cycle(-1);
      case "palette": return setPanel({ kind: "palette" });
      case "find": return active.file ? file()?.find() : searchRef.current?.focus();
      case "library": return select({ kind: "library" });
      case "all": return select({ kind: "all" });
      case "inspector": return setInspector((value) => !value);
      case "sidebar": return setSidebar((value) => !value);
      case "list": return updateSetting({ listStyle: "list" });
      case "gallery": return updateSetting({ listStyle: "gallery" });
      case "settings": return setPanel({ kind: "settings" });
      case "back": return step(-1);
      case "forward": return step(1);
      case "link": return setPanel({ kind: "link", href: editor.current?.linkAt() || "" });
      case "zoom-in": return void zoom(1);
      case "zoom-out": return void zoom(-1);
      case "zoom-reset": return void zoom(0);
    }
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || panel) return;
      const target = event.target as HTMLElement;
      const inPage = !!target.closest?.(".ProseMirror");
      const typing = inPage || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName);
      const key = event.key.toLowerCase();
      const digit = /^Digit([1-9])$/.exec(event.code)?.[1];
      const act = (id: string) => (event.preventDefault(), run(id));
      if (event.key === "Escape") return menu || format ? (setMenu(null), setFormat(null)) : setSelected(new Set());
      if (event.altKey && !event.ctrlKey && (key === "arrowleft" || key === "arrowright")) return act(key === "arrowleft" ? "back" : "forward");
      if (event.ctrlKey && event.altKey) return key === "i" ? act("inspector") : key === "s" ? act("sidebar") : undefined;
      if (event.ctrlKey && event.shiftKey) {
        const found = { n: "new-folder", t: "reopen-tab", s: "save-as", f: "find", c: "copy-markdown", "+": "zoom-in" }[key];
        return found ? act(found) : undefined;
      }
      if (event.ctrlKey) {
        if (key === "k") return act(inPage && editor.current?.hasSelection() ? "link" : "palette");
        const found = { n: "new-note", t: "new-tab", w: "close-tab", o: "open", s: "save", f: "find", ",": "settings", pagedown: "next-tab", pageup: "previous-tab", "+": "zoom-in", "=": "zoom-in", "-": "zoom-out", "0": "zoom-reset" }[key];
        if (found) return act(found);
        if (!typing && key === "i") return act("inspector");
        if (!typing && (key === "[" || key === "]")) return act(key === "[" ? "back" : "forward");
        if (digit === "1" || digit === "2") return act(digit === "1" ? "list" : "gallery");
        if (!typing && key === "a" && list.rows.length && view.kind !== "library") return event.preventDefault(), setSelected(new Set(list.rows.map((row) => row.identifier)));
      }
      if (typing || active.file || event.ctrlKey || event.altKey) return;
      if (event.key === "/") return act("palette");
      if (event.key === "Delete" || event.key === "Backspace") return event.preventDefault(), trash(chosen());
      if (event.key === "Enter" && note && !target.closest("button")) return event.preventDefault(), editor.current?.focus();
      if ((event.key === "ArrowDown" || event.key === "ArrowUp") && list.rows.length && view.kind !== "library") {
        event.preventDefault();
        const index = list.rows.findIndex((item) => item.identifier === current);
        const next = list.rows[Math.max(0, Math.min(list.rows.length - 1, index + (event.key === "ArrowDown" ? 1 : -1)))];
        go({ note: next.identifier });
        document.querySelector(`[data-note="${next.identifier}"]`)?.scrollIntoView({ block: "nearest" });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const events = useRef<(type: string, data: any) => void>(() => {});
  events.current = (type, data) => {
    if (type === "close") void leave();
    else if (type === "flush") void saver.flush();
    else if (type === "open") void openFiles(data);
    else if (type === "dark") setDark(data);
    else if (type === "insets") setInsets(data);
    else if (type === "command") run(data);
    else if (type === "cycle") panel || cycle(data);
    else if (type === "focus") file()?.check(), refreshSoon();
  };
  useEffect(() => {
    const stop = listen((type, data) => events.current(type, data));
    const close = () => (setMenu(null), setFormat(null));
    window.addEventListener("click", close);
    window.addEventListener("blur", close);
    // Files dropped outside a note open in a tab, and never replace the page.
    const over = (event: DragEvent) => event.preventDefault();
    const dropped = (event: DragEvent) => {
      if (event.defaultPrevented) return;
      event.preventDefault();
      const paths = (event.dataTransfer?.getData("text/uri-list") || "").split(/\r?\n/).filter((line) => line.startsWith("file:///")).map((line) => decodeURIComponent(line.slice(7)));
      void openFiles(paths);
    };
    window.addEventListener("dragover", over);
    window.addEventListener("drop", dropped);
    return () => {
      stop();
      window.removeEventListener("click", close);
      window.removeEventListener("blur", close);
      window.removeEventListener("dragover", over);
      window.removeEventListener("drop", dropped);
    };
  }, []);

  const isDark = settings.theme === "system" ? dark : settings.theme === "dark";
  useEffect(() => {
    document.documentElement.dataset.theme = isDark ? "dark" : "light";
    call("look", { dark: isDark }).catch(() => {});
  }, [isDark]);

  // The place where the note was being read.
  const noteReady = !!note && !active.file;
  const spotKey = `${active.id} ${note?.identifier}`;
  useEffect(() => {
    if (!noteReady) return;
    scroller.current!.scrollTop = spots.current.get(active.id)?.scroll || 0;
    wantsFocus.current = false;
  }, [spotKey, noteReady]);

  // --- Derived ------------------------------------------------------------------------------

  const vocabulary: Vocabulary = useMemo(() => ({ tags: data.tags, folders: data.folders.filter((folder) => folder.kind === "folder") }), [data]);
  const commands: Command[] = [
    ["new-note", "New note", "Ctrl+N", <PenSquare size={14} />],
    ["new-tab", "New tab", "Ctrl+T", <Plus size={14} />],
    ["open", "Open a text file…", "Ctrl+O", <FileText size={14} />],
    ["import", "Import Markdown…", "", <FileInput size={14} />],
    ["new-folder", "New folder", "Ctrl+Shift+N", <FolderPlus size={14} />],
    ["new-smart", "New smart folder", "", <FolderCog size={14} />],
    ["library", "Show Library", "", <LayoutGrid size={14} />],
    ["all", "Show All Notes", "", <LayoutList size={14} />],
    ["inspector", inspector ? "Hide inspector" : "Show inspector", "Ctrl+Alt+I", <PanelRight size={14} />],
    [settings.listStyle === "list" ? "gallery" : "list", settings.listStyle === "list" ? "View as gallery" : "View as list", settings.listStyle === "list" ? "Ctrl+2" : "Ctrl+1", <LayoutGrid size={14} />],
    ["settings", "Settings", "Ctrl+,", <SettingsIcon size={14} />],
  ].map(([id, title, hint, icon]) => ({ id: id as string, title: t(title as string), hint: hint as string, icon, run: () => run(id as string) }));

  const isLibrary = view.kind === "library";
  const gallery = settings.listStyle === "gallery" && !isLibrary;
  const title = viewTitle(view, data);
  const smart = view.kind === "folder" && data.folders.find((folder) => folder.id === view.folderId)?.kind === "smart";
  const readOnly = !!note?.deleted;
  const tabTitle = (tab: Tab) => tab.file?.name || (placeOf(tab).note && placeOf(tab).view.kind !== "library" ? notes.get(placeOf(tab).note!)?.title || tabTitles.current.get(placeOf(tab).note!) || t("New Note") : viewTitle(placeOf(tab).view, data));
  // The titles of notes that were open when the window closed and have not been read yet.
  const tabTitles = useRef(new Map<string, string>(start.session!.tabs.flatMap((tab) => (placeOf(tab).note && tab.title ? [[placeOf(tab).note!, tab.title] as [string, string]] : []))));
  const titles = tabs.map(tabTitle).join("\n");
  useEffect(() => setTabs((all) => (all.some((tab) => tab.title !== tabTitle(tab)) ? all.map((tab) => ({ ...tab, title: tabTitle(tab) })) : all)), [titles]);

  const act = (command: EditorCommand) => editor.current?.run(command);
  const tool = (label: string, icon: ReactNode, run: (event: React.MouseEvent) => void, on = false) => (
    <button className={`icon-button ${on ? "on" : ""}`} title={t(label)} disabled={readOnly} onMouseDown={(event) => event.preventDefault()} onClick={run}>
      {icon}
    </button>
  );
  const searchField = (canSave: boolean) => (
    <SearchField
      ref={searchRef}
      value={search}
      vocabulary={vocabulary}
      placeholder={t("Search, or try tag: folder: has:")}
      canSave={canSave}
      onChange={setSearch}
      onSubmit={(text) => (text.trim() ? select({ kind: "search", query: text.trim() }) : !isLibrary && select({ kind: "all" }))}
      onSave={() => setPanel({ kind: "save-search", query: search.trim() })}
      onClear={() => (view.kind === "search" ? select({ kind: "all" }) : setSearch(""))}
    />
  );

  const readerPane = (
    <main className="reader">
      <div className="reader-bar">
        <button className={`icon-button ${gallery ? "" : "narrow-only"}`} title={gallery ? t("Back to gallery") : t("Back to list")} onClick={() => go({ note: null })}>
          {gallery ? <LayoutGrid size={15} /> : <List size={15} />}
        </button>
        <button className="icon-button compose" title={t("New note (Ctrl+N)")} onClick={() => newNote()}>
          <PenSquare size={18} />
        </button>
        <span className="spacer" />
        {note && (
          <div className="tool-group">
            {tool("Format", <span className="format-label">Aa</span>, (event) => (event.stopPropagation(), setMenu(null), setFormat(format ? null : { x: Math.max(4, Math.min(window.innerWidth - 260, event.currentTarget.getBoundingClientRect().left)), y: event.currentTarget.getBoundingClientRect().bottom + 6 })), !!format)}
            {tool("Checklist (Ctrl+Shift+L)", <CircleCheck size={15} />, () => act(setStyle("checklist")), style === "checklist")}
            {tool("Table", <Table size={15} />, () => act(insertTable))}
            {tool("Attach a file", <Paperclip size={15} />, attachFiles)}
            {tool("Drawing", <PenTool size={17} />, () => setPanel({ kind: "drawing" }))}
          </div>
        )}
        <span className="spacer" />
        {note && (
          <div className="tool-group">
            <button className={`icon-button ${inspector ? "on" : ""}`} title={t("Inspector (Ctrl+Alt+I)")} onClick={() => run("inspector")}>
              <PanelRight size={17} />
            </button>
            {tool("Export as Markdown…", <Share size={17} />, () => setPanel({ kind: "export", notes: [note] }))}
            <button className="icon-button" title={t("More")} onClick={(event) => openMenu(event, noteMenu([note]), below(event))}>
              <MoreHorizontal size={16} />
            </button>
          </div>
        )}
        <button className="icon-button" title={t("Find")} onClick={() => run(gallery || (current && window.innerWidth <= 640) ? "palette" : "find")}>
          <Search size={17} />
        </button>
      </div>
      {readOnly && (
        <div className="notice">
          <span>{t("This note is in Recently Deleted.")}</span>
          <button className="button small" onClick={() => restore([note!])}>
            {t("Restore")}
          </button>
        </div>
      )}
      <div className="reader-scroll" ref={scroller} onScroll={(event) => remember({ scroll: event.currentTarget.scrollTop })}>
        {note ? (
          <>
            <p className="stamp">{longDate(note.modified)}</p>
            <Editor
              ref={editor}
              note={note}
              font={settings.noteFont}
              readOnly={readOnly}
              cursor={spots.current.get(active.id)?.cursor}
              focus={wantsFocus.current}
              onChange={onChange}
              onCursor={(next) => {
                setCurrentStyle(next);
                const cursor = editor.current?.cursor();
                if (cursor) remember({ cursor });
              }}
              onOpenNote={(identifier, newTab) => go({ note: identifier }, newTab || undefined)}
              onOpenTag={(tag) => select({ kind: "tag", tag })}
              onError={fail}
            />
          </>
        ) : current && problem?.note !== current ? null : current ? (
          <Empty title={t("This note couldn't be opened")} text={problem!.text} />
        ) : (
          <Empty title={list.rows.length ? t("Pick a note") : t("No note selected")} text={list.rows.length ? t("Choose a note from the list.") : t("Notes you write or move here will show up in the list.")} />
        )}
      </div>
    </main>
  );

  const close = () => setPanel(null);
  const done = async (work: Promise<unknown>) => {
    await work;
    close();
    await refresh();
  };

  return (
    <div className={`window ${sidebar ? "" : "no-sidebar"} ${sidebar && !active.file ? "has-side" : ""} ${tabs.length === 1 ? "single" : ""}`} style={{ "--inset-left": `${insets.left}px`, "--inset-right": `${insets.right}px` } as React.CSSProperties}>
      <Strip
        tabs={tabs.map((tab) => ({ tab, title: tabTitle(tab) }))}
        active={active.id}
        insets={insets}
        wide={sidebar && !active.file}
        canBack={!active.file && active.at > 0}
        canForward={!active.file && active.at < active.places.length - 1}
        onSidebar={() => run("sidebar")}
        onFolder={() => run("new-folder")}
        onStep={step}
        onNewNote={() => newNote()}
        onActivate={activate}
        onClose={closeTab}
        onNewTab={() => newNote(true)}
        onReorder={(from, to) =>
          setTabs((all) => {
            const next = [...all];
            next.splice(to, 0, ...next.splice(from, 1));
            return next;
          })
        }
        onMenu={(id, event) =>
          openMenu(event, [
            { label: t("New tab"), icon: <Plus size={14} />, run: () => newNote(true) },
            { label: t("Close tab"), icon: <X size={14} />, run: () => closeTab(id) },
            ...(tabs.length > 1 ? [{ label: t("Close other tabs"), icon: <X size={14} />, run: () => (removeTabs(tabs.filter((tab) => tab.id !== id && !tab.file?.dirty).map((tab) => tab.id)), setActiveId(id)) }] : []),
          ])
        }
      />
      {tabs.map((tab) =>
        tab.file ? (
          <FileView
            key={tab.id}
            ref={(handle) => void (handle ? files.current.set(tab.id, handle) : files.current.delete(tab.id))}
            tab={tab.id}
            name={tab.file.name}
            hidden={tab.id !== active.id}
            saver={saver}
            {...spots.current.get(tab.id)}
            onState={(file) => changeTab(tab.id, (item) => ({ ...item, file }))}
            onSpot={(cursor, scroll) => remember({ cursor, scroll }, tab.id)}
            onError={fail}
          />
        ) : null,
      )}
      {!active.file && (
        <div className={`workspace density-${settings.density} ${inspector && note ? "with-inspector" : ""} ${isLibrary ? "is-library" : ""} ${gallery ? "is-gallery" : ""} ${gallery && current ? "gallery-open" : ""} ${current ? "reading" : ""}`}>
          <Sidebar
            data={data}
            view={view}
            saved={saved}
            onSelect={select}
            onAdd={(event) =>
              openMenu(event, [
                { label: t("New folder"), icon: <FolderPlus size={14} />, run: () => run("new-folder") },
                { label: t("New smart folder"), icon: <FolderCog size={14} />, run: () => run("new-smart") },
              ])
            }
            onFolderMenu={(folder, event) => openMenu(event, folderMenu(folder))}
            onDeleteSaved={(item) => change(async () => setSaved(await call("delete_search", { id: item.id })))}
          />
          {isLibrary ? (
            <div className="library-pane">
              <div className="library-bar">
                {searchField(false)}
                <button className="button primary" onClick={() => newNote()}>
                  <PenSquare size={14} /> {t("New Note")}
                </button>
              </div>
              <Library data={data} {...library} onOpen={(row) => go({ view: { kind: "all" }, note: row.identifier })} onSelect={select} />
            </div>
          ) : (
            <>
              <section className="list-pane" aria-label={title}>
                <header className={`list-head ${search || view.kind === "search" ? "searching" : ""}`}>
                  <div className="list-title">
                    <h1>{title}</h1>
                    <span className="list-count">
                      {list.key === listKey ? many(list.total, "note") : "\u00a0"}
                      {view.kind === "day" ? " " + t(view.field === "created" ? "created" : "edited") : ""}
                    </span>
                  </div>
                  <div className="list-tools">
                    {view.kind === "deleted" && list.total > 0 && (
                      <button className="button small danger-text" onClick={() => setPanel({ kind: "empty" })}>
                        {t("Empty Trash")}
                      </button>
                    )}
                    <button
                      className="icon-button list-more"
                      title={t("Sort")}
                      onClick={(event) =>
                        openMenu(
                          event,
                          [
                            ...([["modified", "Date Edited"], ["created", "Date Created"], ["title", "Title"]] as [Sort, string][]).map(([value, label]) => ({ label: t(label), icon: <span className="tick">{sort === value ? "✓" : ""}</span>, run: () => setSort(value) })),
                            "line",
                            settings.listStyle === "list"
                              ? { label: t("View as gallery"), icon: <LayoutGrid size={14} />, run: () => updateSetting({ listStyle: "gallery" }) }
                              : { label: t("View as list"), icon: <LayoutList size={14} />, run: () => updateSetting({ listStyle: "list" }) },
                            { label: t("Go to anything (Ctrl+K)"), icon: <CommandIcon size={14} />, run: () => run("palette") },
                          ],
                          below(event),
                        )
                      }
                    >
                      <MoreHorizontal size={18} />
                    </button>
                    <button className="icon-button list-compose" title={t("New note (Ctrl+N)")} onClick={() => newNote()}>
                      <PenSquare size={15} />
                    </button>
                  </div>
                  {searchField(view.kind === "search" && search.trim() === view.query && !saved.some((item) => item.query === view.query))}
                  {view.kind === "deleted" && <p className="coverage">{t("Deleted notes stay here for 30 days.")}</p>}
                  {selected.size > 1 && (
                    <div className="selection-bar">
                      <span>{t("{n} selected", { n: selected.size })}</span>
                      <button className="button small" onClick={() => (view.kind === "deleted" ? restore(chosen()) : setPanel({ kind: "move", notes: chosen() }))}>
                        {view.kind === "deleted" ? t("Restore") : t("Move")}
                      </button>
                      <button className="button small danger-text" onClick={() => trash(chosen())}>
                        {t("Delete")}
                      </button>
                    </div>
                  )}
                </header>
                <div
                  key={list.key}
                  className="list-scroll"
                  onFocus={(event) => event.currentTarget.classList.add("focused")}
                  onBlur={(event) => event.currentTarget.contains(event.relatedTarget) || event.currentTarget.classList.remove("focused")}
                  onScroll={(event) => {
                    const box = event.currentTarget;
                    if (list.next !== null && box.scrollTop + box.clientHeight > box.scrollHeight - 900) void loadList(true);
                  }}
                >
                  {list.error ? (
                    <Empty title={t("These notes couldn't be loaded")} text={list.error} action={<button className="button" onClick={() => loadList()}>{t("Try again")}</button>} />
                  ) : !list.rows.length ? (
                    list.key === listKey && <Empty title={view.kind === "search" ? t("No matches") : t("No notes here")} text={view.kind !== "search" ? t("Notes you add here will show up in this list.") : isStructured(view.query) ? t("Try removing a filter.") : t("Try fewer words, or a tag: or folder: filter.")} />
                  ) : (
                    <NoteList
                      rows={list.rows}
                      selected={selected}
                      current={current}
                      sort={sort}
                      pinnedFirst={!["pinned", "deleted"].includes(view.kind) && sort !== "title"}
                      showFolder={view.kind !== "deleted" && (view.kind !== "folder" || smart)}
                      showThumbnails={settings.showThumbnails}
                      style={settings.listStyle}
                      onOpen={openRow}
                      onDragStart={startDrag}
                      onContext={(row, event) => openMenu(event, noteMenu(selected.has(row.identifier) && selected.size > 1 ? chosen() : [row]))}
                    />
                  )}
                </div>
              </section>
              {readerPane}
            </>
          )}
          {inspector && note && !isLibrary && (
            <Inspector key={note.identifier} note={note} onClose={() => setInspector(false)} onJump={(index) => editor.current?.jump(index)} onOpenNote={(identifier) => go({ note: identifier })} onSaveAttachment={saveAttachment} onError={fail} />
          )}
        </div>
      )}

      {menu && <MenuView menu={menu} onClose={() => setMenu(null)} />}
      {format && <FormatMenu at={format} style={style} onRun={act} onLink={() => run("link")} />}

      {panel?.kind === "palette" && (
        <Palette commands={commands} folders={data.folders} tags={data.tags} onOpenNote={(identifier) => go({ note: identifier, ...((isLibrary || active.file) && { view: { kind: "all" } as View }) })} onFolder={(folder) => select({ kind: "folder", folderId: folder.id })} onTag={(tag) => select({ kind: "tag", tag })} onSearch={(text) => select({ kind: "search", query: text })} onClose={close} />
      )}
      {panel?.kind === "settings" && <SettingsSheet settings={settings} folders={data.folders} onChange={updateSetting} onClose={close} />}
      {panel?.kind === "drawing" && note && <Drawing onClose={close} onInsert={(image) => { editor.current?.attach([image]); close(); }} />}
      {panel?.kind === "move" && (
        <FolderPicker
          folders={data.folders.filter((folder) => panel.notes.some((row) => row.folderId !== folder.id))}
          title={panel.notes.length === 1 ? t("Move “{name}”", { name: panel.notes[0].title || t("New Note") }) : t("Move {n} notes", { n: panel.notes.length })}
          onCancel={close}
          onChoose={(folder) => (close(), moveNotes(panel.notes, folder!))}
        />
      )}
      {panel?.kind === "export" && (
        <TemplatePicker templates={start.templates} title={panel.notes.length === 1 ? t("Export “{name}”", { name: panel.notes[0].title || t("New Note") }) : t("Export {n} notes", { n: panel.notes.length })} onCancel={close} onChoose={(name) => (close(), exportNotes(panel.notes, "markdown", name))} />
      )}
      {panel?.kind === "tags" && note && <TagSheet tags={note.tags} known={data.tags.map((tag) => tag.name)} onCancel={close} onChange={(tag, add) => change(async () => put(await call<NoteDetail>("tag", { identifier: note.identifier, tag, add })))} />}
      {panel?.kind === "folder" && (
        <TextSheet title={t("New folder")} fields={[{ label: t("Name"), placeholder: t("Folder name") }]} action={t("Create folder")} onCancel={close} onSubmit={([name]) => done(call<number>("folder_create", { name, parent: panel.parent }).then((id) => select({ kind: "folder", folderId: id })))} />
      )}
      {panel?.kind === "smart" && (
        <TextSheet
          title={panel.folder ? t("Smart folder") : t("New smart folder")}
          fields={[{ label: t("Name"), placeholder: t("Folder name"), value: panel.folder?.name }, { label: t("It shows the notes that match this search"), placeholder: "tag: folder: has: created:", value: panel.folder?.query || panel.query }]}
          action={panel.folder ? t("Save") : t("Create folder")}
          onCancel={close}
          onSubmit={([name, query]) => done(panel.folder ? call("folder_update", { id: panel.folder.id, name, query }) : call<number>("folder_create", { name, query }).then((id) => select({ kind: "folder", folderId: id })))}
        />
      )}
      {panel?.kind === "rename" && <TextSheet title={t("Rename folder")} fields={[{ label: t("Name"), value: panel.folder.name }]} action={t("Rename")} onCancel={close} onSubmit={([name]) => done(call("folder_update", { id: panel.folder.id, name }))} />}
      {panel?.kind === "move-folder" && (
        <FolderPicker folders={data.folders.filter((folder) => folder.id !== panel.folder.id && !folder.path.startsWith(panel.folder.path + "/"))} root title={t("Move “{name}”", { name: panel.folder.name })} onCancel={close} onChoose={(folder) => (close(), change(() => call("folder_move", { id: panel.folder.id, parent: folder?.id ?? null })))} />
      )}
      {panel?.kind === "delete-folder" && <AskSheet title={t("Delete “{name}”?", { name: panel.folder.name })} text={t("Its notes go to Recently Deleted.")} actions={[{ label: t("Delete"), className: "danger", run: () => removeFolder(panel.folder) }]} onCancel={close} />}
      {(panel?.kind === "erase" || panel?.kind === "empty") && <AskSheet title={t("Delete permanently?")} text={t("This cannot be undone.")} actions={[{ label: t("Delete Permanently"), className: "danger", run: () => erase(panel.kind === "erase" ? panel.notes : null) }]} onCancel={close} />}
      {panel?.kind === "save-search" && (
        <TextSheet title={t("Save search")} fields={[{ label: panel.query, placeholder: t("Name this search") }]} action={t("Save search")} onCancel={close} onSubmit={async ([name]) => (setSaved(await call("save_search", { name, query: panel.query })), close())} />
      )}
      {panel?.kind === "link" && (
        <TextSheet
          title={t("Add link")}
          fields={[{ label: t("Address"), placeholder: "https://", value: panel.href }]}
          action={t("Save")}
          extra={panel.href ? { label: t("Remove link"), run: () => (close(), setTimeout(() => act(setLink(null)))) } : undefined}
          onCancel={close}
          onSubmit={async ([href]) => (close(), void setTimeout(() => act(setLink(LINK.test(href) ? href : `https://${href}`))))}
        />
      )}
      {panel?.kind === "close-file" && (
        <AskSheet
          title={t("Save the changes to “{name}”?", { name: panel.tab.file!.name })}
          text={t("Without saving, they are lost.")}
          actions={[
            { label: t("Don't Save"), run: () => (close(), saver.drop(`file:${panel.tab.id}`), removeTabs([panel.tab.id])) },
            { label: t("Save"), className: "primary", run: async () => (close(), (await files.current.get(panel.tab.id)?.save(false)) && removeTabs([panel.tab.id])) },
          ]}
          onCancel={close}
        />
      )}

      {drag && (
        <div className="drag-ghost" style={{ left: drag.x + 14, top: drag.y + 10 }} aria-hidden>
          {drag.notes.length === 1 ? drag.notes[0].title || t("New Note") : many(drag.notes.length, "note")}
        </div>
      )}
      {drag?.over != null && <style>{`[data-drop-folder="${drag.over}"]{background:var(--gold-soft);box-shadow:inset 0 0 0 1.5px var(--gold)}`}</style>}
      {unsaved && (
        <div className="toast warning" role="alert">
          {t("Your last changes are not saved yet: {error}", { error: unsaved })}
        </div>
      )}
      {toast && !unsaved && (
        <div className="toast" role="status">
          {toast.text}
          {toast.action && <button onClick={() => (setToast(null), toast.action!.run())}>{toast.action.label}</button>}
        </div>
      )}
    </div>
  );
}

const setLink = (href: string | null): EditorCommand => (state, dispatch) => {
  const { from, to, empty, $from } = state.selection;
  const mark = schema.marks.link;
  let [start, end] = [from, to];
  if (empty) {
    // With only the cursor inside a link, all of it changes.
    const at = $from.parent.childAfter($from.parentOffset);
    if (!at.node || !mark.isInSet(at.node.marks)) return false;
    start = $from.start() + at.offset;
    end = start + at.node.nodeSize;
  }
  const tr = state.tr.removeMark(start, end, mark);
  dispatch?.(href ? tr.addMark(start, end, mark.create({ href })) : tr);
  return true;
};

function MenuView({ menu, onClose }: { menu: Menu; onClose(): void }) {
  const height = menu.items.reduce((sum, item) => sum + (item === "line" ? 9 : 31), 12);
  // It can open under the pointer near an edge: only a chosen item closes it,
  // never the button release that opened it.
  return (
    <div className="menu" role="menu" style={{ left: Math.min(menu.x, window.innerWidth - 236), top: Math.max(8, Math.min(menu.y, window.innerHeight - height - 8)) }} onClick={(event) => event.stopPropagation()}>
      {menu.items.map((item, index) =>
        item === "line" ? (
          <hr key={index} />
        ) : (
          <button key={index} role="menuitem" className={`menu-item ${item.danger ? "danger-text" : ""}`} onClick={() => (onClose(), item.run())}>
            {item.icon}
            {item.label}
          </button>
        ),
      )}
    </div>
  );
}

const STYLES: [Block["style"], string, string][] = [
  ["heading", "Heading", "Ctrl+Shift+H"],
  ["subheading", "Subheading", "Ctrl+Shift+J"],
  ["body", "Body", "Ctrl+Shift+B"],
  ["monospaced", "Monospaced", "Ctrl+Shift+M"],
  ["bulleted", "Bulleted list", "* "],
  ["dashed", "Dashed list", "- "],
  ["numbered", "Numbered list", "1. "],
  ["quote", "Block quote", "> "],
];

function FormatMenu({ at, style, onRun, onLink }: { at: { x: number; y: number }; style: Block["style"]; onRun(command: EditorCommand): void; onLink(): void }) {
  const mark = (name: string, label: string, icon: ReactNode) => (
    <button className="icon-button" title={t(label)} onMouseDown={(event) => event.preventDefault()} onClick={() => onRun(toggleMark(schema.marks[name]))}>
      {icon}
    </button>
  );
  const item = (label: string, run: () => void, detail = "", className = "") => (
    <button key={label} role="menuitem" className={`menu-item ${className}`} onMouseDown={(event) => event.preventDefault()} onClick={run}>
      <span className="spacer">{t(label)}</span>
      <span className="menu-key">{detail}</span>
    </button>
  );
  return (
    <div className="menu format" role="menu" style={{ left: at.x, top: at.y }} onClick={(event) => event.stopPropagation()}>
      <div className="format-marks">
        {mark("bold", "Bold", <Bold size={15} />)}
        {mark("italic", "Italic", <Italic size={15} />)}
        {mark("underlined", "Underline", <Underline size={15} />)}
        {mark("strikethrough", "Strikethrough", <Strikethrough size={15} />)}
        {mark("highlight", "Highlight", <Highlighter size={15} />)}
        <button className="icon-button" title={t("Add link…")} onMouseDown={(event) => event.preventDefault()} onClick={onLink}>
          <LinkIcon size={15} />
        </button>
      </div>
      <hr />
      {STYLES.map(([name, label, key]) => item(label, () => onRun(setStyle(name)), key, `style-${name} ${style === name ? "on" : ""}`))}
      {style === "table" && (
        <>
          <hr />
          {item("Add row", () => onRun(addRowAfter))}
          {item("Add column", () => onRun(addColumnAfter))}
          {item("Delete row", () => onRun(deleteRow))}
          {item("Delete column", () => onRun(deleteColumn))}
          {item("Delete table", () => onRun(deleteTable), "", "danger-text")}
        </>
      )}
    </div>
  );
}

function Empty({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  return (
    <div className="empty">
      <h2>{title}</h2>
      <p>{text}</p>
      {action}
    </div>
  );
}

async function begin() {
  const root = createRoot(document.getElementById("root")!);
  try {
    const start = await call<Start>("start");
    setLanguage(start.language);
    let first: string | null = null;
    if (start.new && !start.session) {
      first = (await call<NoteDetail>("create", { folder: 1, blocks: welcome() })).identifier;
      start.bootstrap = await call<Bootstrap>("bootstrap");
    }
    start.session ??= { tabs: [noteTab({ view: { kind: first ? "all" : "library" }, note: first })], active: "", sidebar: true, inspector: false, sort: "modified" };
    root.render(<App start={start} />);
  } catch (error) {
    root.render(<Empty title={t("Notes couldn't start")} text={message(error)} />);
  }
}

void begin();
