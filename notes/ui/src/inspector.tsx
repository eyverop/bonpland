// The inspector beside a note: its outline, facts, connections, and files.
import { useState } from "react";
import { ArrowUpRight, Download, FileText, Link2, Paperclip, X } from "lucide-react";
import { call } from "./bridge";
import { fileSize, mediumDate } from "./format";
import { many, t } from "./i18n";
import type { About, Attachment } from "./types";

type Tab = "outline" | "info" | "links" | "files";

type Props = {
  note: About;
  onClose(): void;
  onJump(blockIndex: number): void;
  onOpenNote(identifier: string): void;
  onSaveAttachment(attachment: Attachment): void;
  onError(error: unknown): void;
};

export function Inspector({ note, onClose, onJump, onOpenNote, onSaveAttachment, onError }: Props) {
  const [tab, setTab] = useState<Tab>(note.outline.length > 2 ? "outline" : "info");
  const links = note.links;
  const files = note.attachments;
  const tabs: [Tab, string, number?][] = [
    ["outline", t("Outline"), note.outline.length],
    ["info", t("Info")],
    ["links", t("Links"), links.length + note.backlinks.length],
    ["files", t("Files"), files.length],
  ];
  return (
    <aside className="inspector" aria-label={t("Note details")}>
      <header className="inspector-head">
        <div className="segmented" role="tablist">
          {tabs.map(([id, label, count]) => (
            <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? "on" : ""} onClick={() => setTab(id)}>
              {label}
              {count ? <span className="seg-count">{count}</span> : null}
            </button>
          ))}
        </div>
        <button className="icon-button small" title={t("Close")} onClick={onClose}>
          <X size={14} />
        </button>
      </header>
      <div className="inspector-body">
        {tab === "outline" &&
          (note.outline.length ? (
            <ol className="outline">
              {note.outline.map((item) => (
                <li key={item.blockIndex} style={{ paddingLeft: (item.level - 1) * 12 }}>
                  <button onClick={() => onJump(item.blockIndex)} className={`outline-${item.level}`}>
                    {item.text}
                  </button>
                </li>
              ))}
            </ol>
          ) : (
            <p className="empty-small">{t("Headings in this note will show up here.")}</p>
          ))}

        {tab === "info" && (
          <dl className="facts">
            <Fact label={t("Folder")} value={note.folder} />
            <Fact label={t("Created")} value={mediumDate(note.created)} />
            <Fact label={t("Edited")} value={mediumDate(note.modified)} />
            <Fact label={t("Length")} value={`${many(note.wordCount, "word")}, ${many(note.charCount, "character")}`} />
            {note.checklist && <Fact label={t("Checklist")} value={t("{done} of {total} done", note.checklist)} progress={note.checklist.done / note.checklist.total} />}
            {note.tags.length > 0 && <Fact label={t("Tags")} value={note.tags.map((tag) => "#" + tag).join(" ")} />}
            <Fact label={t("Pinned")} value={note.pinned ? t("Yes") : t("No")} />
          </dl>
        )}

        {tab === "links" && (
          <>
            <h4 className="inspector-title">{t("Mentioned in")}</h4>
            {note.backlinks.length ? (
              <ul className="link-list">
                {note.backlinks.map((item) => (
                  <li key={item.identifier}>
                    <button onClick={() => onOpenNote(item.identifier)}>
                      <FileText size={13} className="gold" />
                      <span className="link-list-title">{item.title || t("New Note")}</span>
                      <span className="link-list-meta">{item.folder}</span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="empty-small">{t("No other note links here yet.")}</p>
            )}
            <h4 className="inspector-title">{t("Links in this note")}</h4>
            {links.length ? (
              <ul className="link-list">
                {links.map((link, index) => {
                  const target = link.url.startsWith("note:") ? link.url.slice(5) : null;
                  return (
                    <li key={link.url + index}>
                      <button onClick={() => (target ? onOpenNote(target) : call("open_link", { url: link.url }).catch(onError))}>
                        {target ? <FileText size={13} className="gold" /> : <Link2 size={13} />}
                        <span className="link-list-title">{link.title && link.title !== link.url ? link.title : hostOf(link.url)}</span>
                        {!target && <ArrowUpRight size={12} className="link-list-meta" />}
                      </button>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="empty-small">{t("This note has no links.")}</p>
            )}
          </>
        )}

        {tab === "files" &&
          (files.length ? (
            <ul className="file-list">
              {files.map((file) => (
                <li key={file.id}>
                  <Paperclip size={13} />
                  <span className="link-list-title">{file.name}</span>
                  <span className="link-list-meta">{fileSize(file.size)}</span>
                  <button className="icon-button small" title={t("Save to Downloads")} onClick={() => onSaveAttachment(file)}>
                    <Download size={13} />
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="empty-small">{t("No attachments.")}</p>
          ))}
      </div>
    </aside>
  );
}

function Fact({ label, value, progress }: { label: string; value: string; progress?: number }) {
  return (
    <div className="fact">
      <dt>{label}</dt>
      <dd>
        {value}
        {progress != null && (
          <span className="meter" aria-hidden>
            <span style={{ width: `${Math.round(progress * 100)}%` }} />
          </span>
        )}
      </dd>
    </div>
  );
}

function hostOf(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
