// Sidebar: library shortcuts, the folder tree, smart folders, saved searches,
// and the tag browser Notes keeps at the bottom.
import { useMemo, useState } from "react";
import {
  CalendarDays,
  ChevronRight,
  CircleCheck,
  Clock,
  Command,
  Folder as FolderIcon,
  FolderCog,
  LayoutGrid,
  Paperclip,
  Pin,
  Plus,
  Search,
  StickyNote,
  Trash2,
  X,
} from "lucide-react";
import { locale, t } from "./i18n";
import type { Bootstrap, Folder, SavedSearch, View } from "./types";

type Props = {
  data: Bootstrap;
  view: View;
  saved: SavedSearch[];
  onSelect(view: View, event?: React.MouseEvent): void;
  onPalette(): void;
  onAdd(event: React.MouseEvent): void;
  onFolderMenu(folder: Folder, event: React.MouseEvent): void;
  onDeleteSaved(search: SavedSearch): void;
};

export function sameView(a: View, b: View) {
  return JSON.stringify(a) === JSON.stringify(b);
}

export function Sidebar({ data, view, saved, onSelect, onPalette, onAdd, onFolderMenu, onDeleteSaved }: Props) {
  const [collapsed, setCollapsed] = useState<Set<number>>(() => new Set());
  const roots = useMemo(() => buildTree(data.folders), [data.folders]);
  const smart = data.folders.filter((folder) => folder.kind === "smart");
  const counts = data.counts;
  const row = (target: View, icon: React.ReactNode, label: string, count?: number) => (
    <button className={`side-row ${sameView(view, target) ? "active" : ""}`} onClick={(event) => onSelect(target, event)} onAuxClick={(event) => event.button === 1 && onSelect(target, event)}>
      {icon}
      <span className="side-label">{t(label)}</span>
      {count != null && count > 0 && <span className="side-count">{count.toLocaleString(locale)}</span>}
    </button>
  );
  const toggle = (id: number) =>
    setCollapsed((current) => {
      const next = new Set(current);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });

  return (
    <nav className="sidebar" aria-label={t("Folders")}>
      <header className="side-head">
        <span className="brand">
          <span className="brand-mark" aria-hidden />
          Notes
        </span>
        <button className="icon-button" title={t("Go to anything (Ctrl+K)")} onClick={onPalette}>
          <Command size={14} />
        </button>
      </header>
      <div className="side-scroll">
        <div className="side-group">
          {row({ kind: "library" }, <LayoutGrid size={15} />, "Library")}
          {row({ kind: "all" }, <StickyNote size={15} />, "All Notes", counts.all)}
          {row({ kind: "pinned" }, <Pin size={15} />, "Pinned", counts.pinned)}
          {row({ kind: "today" }, <Clock size={15} />, "Edited Today", counts.today)}
          {row({ kind: "week" }, <CalendarDays size={15} />, "This Week", counts.week)}
          {row({ kind: "checklists" }, <CircleCheck size={15} />, "Checklists", counts.checklists)}
          {row({ kind: "attachments" }, <Paperclip size={15} />, "Attachments", counts.attachments)}
        </div>

        <section className="side-group">
          <h2 className="side-title">
            {t("Folders")}
            <button className="icon-button small" title={t("New folder")} onClick={onAdd}>
              <Plus size={13} />
            </button>
          </h2>
          {roots.map((node) => (
            <FolderRows key={node.folder.id} node={node} depth={0} view={view} collapsed={collapsed} onToggle={toggle} onSelect={onSelect} onMenu={onFolderMenu} />
          ))}
          {(counts.deleted > 0 || view.kind === "deleted") && row({ kind: "deleted" }, <Trash2 size={15} />, "Recently Deleted", counts.deleted)}
        </section>

        {smart.length > 0 && (
          <section className="side-group">
            <h2 className="side-title">{t("Smart Folders")}</h2>
            {smart.map((folder) => (
              <button key={folder.id} className={`side-row ${sameView(view, { kind: "folder", folderId: folder.id }) ? "active" : ""}`} onClick={(event) => onSelect({ kind: "folder", folderId: folder.id }, event)} onContextMenu={(event) => onFolderMenu(folder, event)}>
                <FolderCog size={15} className="gold" />
                <span className="side-label">{folder.name}</span>
                {folder.noteCount > 0 && <span className="side-count">{folder.noteCount.toLocaleString(locale)}</span>}
              </button>
            ))}
          </section>
        )}

        {saved.length > 0 && (
          <section className="side-group">
            <h2 className="side-title">{t("Saved Searches")}</h2>
            {saved.map((search) => (
              <div key={search.id} className="saved-row">
                <button
                  className={`side-row ${sameView(view, { kind: "search", query: search.query }) ? "active" : ""}`}
                  onClick={() => onSelect({ kind: "search", query: search.query })}
                  title={search.query}
                >
                  <Search size={15} />
                  <span className="side-label">{search.name}</span>
                </button>
                <button className="icon-button small saved-remove" title={t("Remove “{name}”", { name: search.name })} onClick={() => onDeleteSaved(search)}>
                  <X size={12} />
                </button>
              </div>
            ))}
          </section>
        )}

        {data.tags.length > 0 && (
          <section className="side-group tags">
            <h2 className="side-title">{t("Tags")}</h2>
            <div className="tag-cloud">
              {data.tags.map((tag) => (
                <button key={tag.name} className={`tag-chip ${sameView(view, { kind: "tag", tag: tag.name }) ? "active" : ""}`} onClick={() => onSelect({ kind: "tag", tag: tag.name })}>
                  #{tag.name}
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    </nav>
  );
}

type Node = { folder: Folder; children: Node[] };

function buildTree(folders: Folder[]): Node[] {
  const nodes = new Map<number, Node>();
  const roots: Node[] = [];
  for (const folder of folders) if (folder.kind === "folder") nodes.set(folder.id, { folder, children: [] });
  for (const node of nodes.values()) (nodes.get(node.folder.parentId!)?.children || roots).push(node);
  const order = (list: Node[]) => {
    // Notes' order: the default folder, your folders, then names that start with an emoji or symbol.
    const rank = (folder: Folder) => (folder.id === 1 ? 0 : /^[\p{L}\p{N}]/u.test(folder.name) ? 1 : 2);
    list.sort((a, b) => rank(a.folder) - rank(b.folder) || a.folder.name.localeCompare(b.folder.name, locale, { numeric: true }));
    list.forEach((node) => order(node.children));
  };
  order(roots);
  return roots;
}

/** Folders in sidebar order, parents before children, for the folder pickers. */
export function folderOrder(folders: Folder[]): Folder[] {
  const walk = (list: Node[]): Folder[] => list.flatMap((node) => [node.folder, ...walk(node.children)]);
  return walk(buildTree(folders));
}

function FolderRows({ node, depth, view, collapsed, onToggle, onSelect, onMenu }: { node: Node; depth: number; view: View; collapsed: Set<number>; onToggle(id: number): void; onSelect: Props["onSelect"]; onMenu: Props["onFolderMenu"] }) {
  const target: View = { kind: "folder", folderId: node.folder.id };
  const open = !collapsed.has(node.folder.id);
  return (
    <>
      <button className={`side-row folder ${sameView(view, target) ? "active" : ""}`} data-drop-folder={node.folder.id} style={{ paddingLeft: 10 + depth * 14 }} onClick={(event) => onSelect(target, event)} onContextMenu={(event) => onMenu(node.folder, event)}>
        {node.children.length > 0 ? (
          <span
            className={`disclosure ${open ? "open" : ""}`}
            role="button"
            aria-label={open ? t("Collapse") : t("Expand")}
            onClick={(event) => {
              event.stopPropagation();
              onToggle(node.folder.id);
            }}
          >
            <ChevronRight size={12} />
          </span>
        ) : (
          <span className="disclosure" />
        )}
        <FolderIcon size={15} className="gold" />
        <span className="side-label">{node.folder.name}</span>
        {node.folder.noteCount > 0 && <span className="side-count">{node.folder.noteCount.toLocaleString(locale)}</span>}
      </button>
      {open && node.children.map((child) => <FolderRows key={child.folder.id} node={child} depth={depth + 1} view={view} collapsed={collapsed} onToggle={onToggle} onSelect={onSelect} onMenu={onMenu} />)}
    </>
  );
}
