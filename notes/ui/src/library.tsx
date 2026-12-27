// Library: the whole collection at a glance. A year of activity, what's pinned,
// what changed recently, which checklists are still open, and where notes live.
import { useMemo, useState } from "react";
import { CircleCheck, Folder as FolderIcon, Pin } from "lucide-react";
import { isoDay, shortDate } from "./format";
import { locale, many, t } from "./i18n";
import { Picture } from "./picture";
import type { Bootstrap, NoteRow, View } from "./types";

type Props = {
  data: Bootstrap;
  pinned: NoteRow[] | null;
  recent: NoteRow[] | null;
  checklists: NoteRow[] | null;
  onOpen(row: NoteRow): void;
  onSelect(view: View): void;
};

export function Library({ data, pinned, recent, checklists, onOpen, onSelect }: Props) {
  const folders = data.folders.filter((folder) => folder.kind === "folder");
  const counts = data.counts;
  const summary = [
    t("{notes} in {folders}.", { notes: many(counts.all, "note"), folders: many(folders.length, "folder") }),
    counts.today ? t("{today} edited today, {week} this week.", { today: counts.today, week: counts.week }) : counts.week ? t("{week} edited this week.", { week: many(counts.week, "note") }) : "",
  ].join(" ");
  const topFolders = [...folders].sort((a, b) => b.noteCount - a.noteCount).slice(0, 8);
  const topTags = [...data.tags].sort((a, b) => b.count - a.count).slice(0, 16);
  const maxFolder = Math.max(1, ...topFolders.map((folder) => folder.noteCount));

  return (
    <div className="library">
      <header className="library-head">
        <h1>{t("Library")}</h1>
        <p>{summary}</p>
      </header>

      <Heatmap activity={data.activity} onDay={(day, field) => onSelect({ kind: "day", day, field })} />

      {pinned && pinned.length > 0 && (
        <section className="shelf">
          <h2>
            <Pin size={14} className="gold" /> {t("Pinned")}
          </h2>
          <div className="cards">
            {pinned.slice(0, 8).map((row) => (
              <button key={row.identifier} className="card" onClick={() => onOpen(row)}>
                {row.thumb ? <Picture identifier={row.thumb} className="card-image" /> : <span className="card-snippet">{row.bodyPreview}</span>}
                <span className="card-title">{row.title || t("New Note")}</span>
                <span className="card-date">{shortDate(row.modified)}</span>
              </button>
            ))}
          </div>
        </section>
      )}

      <div className="library-columns">
        <section className="shelf">
          <h2>{t("Recently edited")}</h2>
          <ul className="compact-list">
            {(recent || []).slice(0, 8).map((row) => (
              <li key={row.identifier}>
                <button onClick={() => onOpen(row)}>
                  <span className="compact-title">{row.title || t("New Note")}</span>
                  <span className="compact-meta">
                    {row.folder} <span className="compact-date">{shortDate(row.modified)}</span>
                  </span>
                </button>
              </li>
            ))}
            {recent === null && <li className="placeholder-line" />}
          </ul>
        </section>

        <section className="shelf">
          <h2>{t("Open checklists")}</h2>
          {checklists && checklists.length === 0 ? (
            <p className="empty-small">{t("Every checklist is done.")}</p>
          ) : (
            <ul className="compact-list">
              {(checklists || []).slice(0, 8).map((row) => (
                <li key={row.identifier}>
                  <button onClick={() => onOpen(row)}>
                    <span className="compact-title">
                      <CircleCheck size={13} className="gold" /> {row.title || t("New Note")}
                    </span>
                    {row.checklist && row.checklist.total > 0 && (
                      <span className="compact-meta">
                        <span className="meter" aria-hidden>
                          <span style={{ width: `${Math.round((row.checklist.done / row.checklist.total) * 100)}%` }} />
                        </span>
                        {t("{done} of {total}", row.checklist)}
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="library-columns">
        <section className="shelf">
          <h2>{t("Folders")}</h2>
          <ul className="bars">
            {topFolders.map((folder) => (
              <li key={folder.id}>
                <button onClick={() => onSelect({ kind: "folder", folderId: folder.id })}>
                  <FolderIcon size={13} className="gold" />
                  <span className="bar-label">{folder.name}</span>
                  <span className="bar-track">
                    <span style={{ width: `${(folder.noteCount / maxFolder) * 100}%` }} />
                  </span>
                  <span className="bar-value">{folder.noteCount.toLocaleString(locale)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
        {topTags.length > 0 && (
          <section className="shelf">
            <h2>{t("Tags")}</h2>
            <div className="tag-cloud large">
              {topTags.map((tag) => (
                <button key={tag.name} className="tag-chip" onClick={() => onSelect({ kind: "tag", tag: tag.name })}>
                  #{tag.name} <span className="tag-count">{tag.count}</span>
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

// 53 weeks of notes, Monday-first columns. Darker gold means more notes that day.
function Heatmap({ activity, onDay }: { activity: Bootstrap["activity"]; onDay(day: string, field: "created" | "modified"): void }) {
  const [field, setField] = useState<"created" | "modified">("created");
  const values = activity[field];
  const start = useMemo(() => {
    const [y, m, d] = activity.start.split("-").map(Number);
    return new Date(y, m - 1, d);
  }, [activity.start]);
  const total = values.reduce((sum, value) => sum + value, 0);
  const levels = useMemo(() => thresholds(values), [values]);
  const weeks = Math.ceil(values.length / 7);
  const months: { label: string; column: number }[] = [];
  for (let week = 0; week < weeks; week++) {
    const date = new Date(start.getFullYear(), start.getMonth(), start.getDate() + week * 7);
    const previous = new Date(date.getFullYear(), date.getMonth(), date.getDate() - 7);
    if (week === 0 || date.getMonth() !== previous.getMonth()) {
      // A partial month that ends within three columns would collide with the next label.
      const last = months[months.length - 1];
      if (last && week - last.column < 3) months.pop();
      months.push({ label: date.toLocaleDateString(locale, { month: "short" }), column: week });
    }
  }
  return (
    <section className="heatmap-block">
      <header className="heatmap-head">
        <h2>{field === "created" ? t("{notes} in the past year", { notes: many(total, "new note") }) : t("{notes} last edited in the past year", { notes: many(total, "note") })}</h2>
        <div className="segmented small" role="tablist">
          <button className={field === "created" ? "on" : ""} onClick={() => setField("created")}>
            {t("New notes")}
          </button>
          <button className={field === "modified" ? "on" : ""} onClick={() => setField("modified")}>
            {t("Last edits")}
          </button>
        </div>
      </header>
      <div className="heatmap" style={{ gridTemplateColumns: `repeat(${weeks}, minmax(0, 13px))` }}>
        {months.map((month) => (
          <span key={month.column} className="heatmap-month" style={{ gridColumn: month.column + 1 }}>
            {month.label}
          </span>
        ))}
        {values.map((value, index) => {
          const date = new Date(start.getFullYear(), start.getMonth(), start.getDate() + index);
          const day = isoDay(date);
          return (
            <button
              key={index}
              className={`cell l${level(value, levels)}`}
              style={{ gridColumn: Math.floor(index / 7) + 1, gridRow: (index % 7) + 2 }}
              title={`${date.toLocaleDateString(locale, { weekday: "long", month: "long", day: "numeric" })}: ${many(value, "note")}`}
              aria-label={`${day}: ${value}`}
              disabled={!value}
              onClick={() => onDay(day, field)}
            />
          );
        })}
      </div>
    </section>
  );
}

// Quartiles of the non-zero days, so one busy day doesn't wash out the year.
function thresholds(values: number[]) {
  const busy = values.filter((value) => value > 0).sort((a, b) => a - b);
  if (!busy.length) return [1, 1, 1];
  const at = (fraction: number) => busy[Math.min(busy.length - 1, Math.floor(fraction * busy.length))];
  return [at(0.25), at(0.5), at(0.75)];
}

function level(value: number, [q1, q2, q3]: number[]) {
  if (!value) return 0;
  if (value <= q1) return 1;
  if (value <= q2) return 2;
  if (value <= q3) return 3;
  return 4;
}
