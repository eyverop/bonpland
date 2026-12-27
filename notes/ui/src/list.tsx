// The note list: date sections like Notes, with previews, thumbnails, and
// multiple selection. Gallery shows the same rows as cards.
import { memo } from "react";
import { CircleCheck, Paperclip, Pin } from "lucide-react";
import { groupRows, shortDate } from "./format";
import { t } from "./i18n";
import { Picture } from "./picture";
import type { NoteRow, Sort } from "./types";

type Props = {
  rows: NoteRow[];
  selected: Set<string>;
  current: string | null;
  sort: Sort;
  pinnedFirst: boolean;
  showFolder: boolean;
  showThumbnails: boolean;
  style: "list" | "gallery";
  onOpen(row: NoteRow, event: React.MouseEvent): void;
  onContext(row: NoteRow, event: React.MouseEvent): void;
  onDragStart(row: NoteRow, event: React.PointerEvent): void;
};

export function NoteList({ rows, selected, current, sort, pinnedFirst, showFolder, showThumbnails, style, onOpen, onContext, onDragStart }: Props) {
  const groups = groupRows(rows, { sort, pinnedFirst });
  return (
    <div className={`rows ${style}`} role="listbox" aria-multiselectable>
      {groups.map((group) => (
        <section key={group.title} className="row-group">
          <h3 className="row-section">{group.title}</h3>
          <div className="row-items">
            {group.rows.map((row) => (
              <Row
                key={row.identifier}
                row={row}
                active={current === row.identifier}
                selected={selected.has(row.identifier)}
                showFolder={showFolder}
                showThumbnail={showThumbnails}
                sort={sort}
                style={style}
                onOpen={onOpen}
                onContext={onContext}
                onDragStart={onDragStart}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

const Row = memo(function Row({ row, active, selected, showFolder, showThumbnail, sort, style, onOpen, onContext, onDragStart }: {
  row: NoteRow;
  active: boolean;
  selected: boolean;
  showFolder: boolean;
  showThumbnail: boolean;
  sort: Props["sort"];
  style: Props["style"];
  onOpen: Props["onOpen"];
  onContext: Props["onContext"];
  onDragStart: Props["onDragStart"];
}) {
  const date = shortDate(sort === "created" ? row.created : row.modified);
  const preview = row.bodyPreview || t("No additional text");
  const thumb = showThumbnail && row.thumb ? <Picture identifier={row.thumb} className="thumb" /> : null;
  const props = {
    role: "option",
    "aria-selected": selected || active,
    "data-note": row.identifier,
    className: `row ${active ? "current" : ""} ${selected ? "selected" : ""}`,
    onClick: (event: React.MouseEvent) => onOpen(row, event),
    onAuxClick: (event: React.MouseEvent) => event.button === 1 && onOpen(row, event),
    onPointerDown: (event: React.PointerEvent) => event.button === 0 && onDragStart(row, event),
    onContextMenu: (event: React.MouseEvent) => {
      event.preventDefault();
      onContext(row, event);
    },
  };
  if (style === "gallery")
    return (
      <button {...props}>
        <span className="card-face">{thumb || <span className="card-text">{preview}</span>}</span>
        <span className="card-title">
          {row.pinned && <Pin size={11} className="gold" />}
          <span className="row-title-text">{row.title || t("New Note")}</span>
        </span>
        <span className="card-date">{date}</span>
      </button>
    );
  return (
    <button {...props}>
      <span className="row-main">
        <span className="row-title">
          {row.pinned && <Pin size={11} className="gold pin" />}
          <span className="row-title-text">{row.title || t("New Note")}</span>
        </span>
        <span className="row-meta">
          <span className="row-date">{date}</span>
          <span className="row-preview">{preview}</span>
        </span>
        {(showFolder || row.checklist || row.tags.length > 0) && (
          <span className="row-foot">
            {showFolder && row.folder && <span className="row-folder">{row.folder}</span>}
            {row.checklist && row.checklist.total > 0 && (
              <span className="row-progress" title={t("{done} of {total} done", row.checklist)}>
                <CircleCheck size={11} /> {row.checklist.done}/{row.checklist.total}
              </span>
            )}
            {!thumb && row.attachmentCount > 0 && <Paperclip size={11} />}
            {row.tags.slice(0, 3).map((tag) => (
              <span key={tag} className="row-tag">
                #{tag}
              </span>
            ))}
          </span>
        )}
      </span>
      {thumb}
    </button>
  );
});
