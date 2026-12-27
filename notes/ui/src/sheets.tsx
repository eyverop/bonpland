// The panels that open over the notes: folders, tags, templates, names, settings and questions.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { FileText, Folder as FolderIcon, Hash, X } from "lucide-react";
import { call } from "./bridge";
import { t } from "./i18n";
import { folderOrder } from "./sidebar";
import type { Folder, Settings } from "./types";

export function Sheet({ children, label, wide, onClose }: { children: ReactNode; label: string; wide?: boolean; onClose(): void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    if (!box.current!.contains(before)) box.current!.focus();
    return () => {
      if (before?.isConnected) before.focus({ preventScroll: true });
    };
  }, []);
  return (
    <div className="scrim" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div
        ref={box}
        className={`sheet ${wide ? "wide" : ""}`}
        role="dialog"
        aria-modal
        aria-label={label}
        tabIndex={-1}
        onKeyDown={(event) => {
          event.stopPropagation();
          if (event.key === "Escape") onClose();
          if (event.key !== "Tab") return;
          const stops = [...box.current!.querySelectorAll<HTMLElement>("button:not(:disabled), input, select")];
          const edge = event.shiftKey ? stops[0] : stops[stops.length - 1];
          if (document.activeElement === edge || document.activeElement === box.current) event.preventDefault(), (event.shiftKey ? stops[stops.length - 1] : stops[0])?.focus();
        }}
      >
        {children}
      </div>
    </div>
  );
}

const Head = ({ children }: { children: ReactNode }) => (
  <header className="sheet-head">
    <h2>{children}</h2>
  </header>
);

export function FolderPicker({ folders, title, root, onCancel, onChoose }: { folders: Folder[]; title: string; root?: boolean; onCancel(): void; onChoose(folder: Folder | null): void }) {
  const [filter, setFilter] = useState("");
  const options = folderOrder(folders).filter((folder) => folder.path.toLowerCase().includes(filter.toLowerCase()));
  return (
    <Sheet onClose={onCancel} label={title}>
      <Head>{title}</Head>
      <div className="sheet-body">
        <input className="field" autoFocus placeholder={t("Filter folders")} value={filter} onChange={(event) => setFilter(event.target.value)} onKeyDown={(event) => event.key === "Enter" && options.length && onChoose(options[0])} />
        <ul className="folder-options">
          {root && !filter && (
            <li>
              <button onClick={() => onChoose(null)}>
                <X size={14} />
                <span>{t("Not inside another folder")}</span>
              </button>
            </li>
          )}
          {options.map((folder) => (
            <li key={folder.id}>
              <button onClick={() => onChoose(folder)}>
                <FolderIcon size={14} className="gold" />
                <span>{folder.path}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Sheet>
  );
}

/** Picks a Markdown export template. An empty name is the plain export. */
export function TemplatePicker({ templates, title, onCancel, onChoose }: { templates: string[]; title: string; onCancel(): void; onChoose(name: string | null): void }) {
  return (
    <Sheet onClose={onCancel} label={title}>
      <Head>{title}</Head>
      <div className="sheet-body">
        <p className="sheet-note">{t("Choose a template. The file goes to Downloads.")}</p>
        <ul className="folder-options">
          {[null, ...templates].map((name) => (
            <li key={name}>
              <button autoFocus={name === null} onClick={() => onChoose(name)}>
                <FileText size={14} className="gold" />
                <span>{t(name ?? "Standard Markdown")}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Sheet>
  );
}

export function TagSheet({ tags, known, onCancel, onChange }: { tags: string[]; known: string[]; onCancel(): void; onChange(tag: string, add: boolean): void }) {
  const [value, setValue] = useState("");
  const clean = value.trim().replace(/[^\p{L}\p{N}_-]/gu, "");
  const matches = known.filter((tag) => clean && tag.toLowerCase().startsWith(clean.toLowerCase()) && !tags.includes(tag)).slice(0, 6);
  const add = (tag: string) => (onChange(tag, true), setValue(""));
  return (
    <Sheet onClose={onCancel} label={t("Tags")}>
      <Head>{t("Tags")}</Head>
      <div className="sheet-body">
        <div className="tag-cloud">
          {tags.map((tag) => (
            <span key={tag} className="tag-chip removable">
              #{tag}
              <button title={t("Remove #{tag}", { tag })} onClick={() => onChange(tag, false)}>
                <X size={11} />
              </button>
            </span>
          ))}
          {!tags.length && <p className="empty-small">{t("No tags yet.")}</p>}
        </div>
        <form className="tag-add" onSubmit={(event) => (event.preventDefault(), /\p{L}/u.test(clean) && add(clean))}>
          <Hash size={14} />
          <input autoFocus className="field" placeholder={t("Add a tag")} aria-label={t("Add a tag")} value={value} onChange={(event) => setValue(event.target.value)} />
        </form>
        {matches.length > 0 && (
          <div className="tag-cloud">
            {matches.map((tag) => (
              <button key={tag} className="tag-chip" onClick={() => add(tag)}>
                #{tag}
              </button>
            ))}
          </div>
        )}
      </div>
      <footer className="sheet-foot">
        <p className="guard">{t("A tag is a word with # in front, anywhere in the note.")}</p>
        <div className="sheet-actions">
          <button className="button" onClick={onCancel}>
            {t("Done")}
          </button>
        </div>
      </footer>
    </Sheet>
  );
}

export type Field = { label: string; placeholder?: string; value?: string };

/** One or more lines of text; the answer of "onSubmit" says what went wrong. */
export function TextSheet({ title, fields, action, extra, onCancel, onSubmit }: { title: string; fields: Field[]; action: string; extra?: { label: string; run(): void }; onCancel(): void; onSubmit(values: string[]): Promise<unknown> }) {
  const [values, setValues] = useState(fields.map((field) => field.value || ""));
  const [error, setError] = useState("");
  const submit = () => onSubmit(values.map((value) => value.trim())).catch((problem) => setError(t(problem.message)));
  return (
    <Sheet onClose={onCancel} label={title}>
      <form onSubmit={(event) => (event.preventDefault(), values.every((value) => value.trim()) && submit())}>
        <Head>{title}</Head>
        <div className="sheet-body">
          {fields.map((field, index) => (
            <label key={field.label} className="field-label">
              {field.label}
              <input
                className="field"
                autoFocus={!index}
                placeholder={field.placeholder}
                value={values[index]}
                onFocus={(event) => event.target.select()}
                onChange={(event) => setValues(values.map((value, at) => (at === index ? event.target.value : value)))}
              />
            </label>
          ))}
          {error && <p className="sheet-error">{error}</p>}
        </div>
        <footer className="sheet-foot">
          <div className="sheet-actions">
            {extra && (
              <button type="button" className="button link-danger" onClick={extra.run}>
                {extra.label}
              </button>
            )}
            <span className="spacer" />
            <button type="button" className="button" onClick={onCancel}>
              {t("Cancel")}
            </button>
            <button type="submit" className="button primary" disabled={!values.every((value) => value.trim())}>
              {action}
            </button>
          </div>
        </footer>
      </form>
    </Sheet>
  );
}

export function AskSheet({ title, text, actions, onCancel }: { title: string; text: string; actions: { label: string; className?: string; run(): void }[]; onCancel(): void }) {
  return (
    <Sheet onClose={onCancel} label={title}>
      <Head>{title}</Head>
      <div className="sheet-body">
        <p className="target">{text}</p>
      </div>
      <footer className="sheet-foot">
        <div className="sheet-actions">
          <button className="button" onClick={onCancel}>
            {t("Cancel")}
          </button>
          {actions.map((action, index) => (
            <button key={action.label} autoFocus={index === actions.length - 1} className={`button ${action.className || ""}`} onClick={action.run}>
              {action.label}
            </button>
          ))}
        </div>
      </footer>
    </Sheet>
  );
}

export function SettingsSheet({ settings, folders, onChange, onClose }: { settings: Settings; folders: Folder[]; onChange(patch: Partial<Settings>): void; onClose(): void }) {
  const choice = <K extends keyof Settings>(label: string, key: K, options: [Settings[K], string][]) => (
    <div className="setting">
      <span>{t(label)}</span>
      <div className="segmented small" role="radiogroup" aria-label={t(label)}>
        {options.map(([value, text]) => (
          <button key={text} role="radio" aria-checked={settings[key] === value} className={settings[key] === value ? "on" : ""} onClick={() => onChange({ [key]: value } as Partial<Settings>)}>
            {t(text)}
          </button>
        ))}
      </div>
    </div>
  );
  return (
    <Sheet onClose={onClose} label={t("Settings")}>
      <Head>{t("Settings")}</Head>
      <div className="sheet-body settings">
        {choice("Appearance", "theme", [["system", "System"], ["light", "Light"], ["dark", "Dark"]])}
        {choice("Font of the notes", "noteFont", [["system", "System"], ["serif", "Serif"], ["mono", "Mono"]])}
        {choice("Rows of the list", "density", [["comfortable", "Comfortable"], ["compact", "Compact"]])}
        {choice("Pictures in the list", "showThumbnails", [[true, "Yes"], [false, "No"]])}
        <label className="setting">
          <span>{t("New notes go to")}</span>
          <span className="folder-picker">
            <FolderIcon size={14} className="gold" />
            <select value={settings.defaultFolder} onChange={(event) => onChange({ defaultFolder: Number(event.target.value) })}>
              {folderOrder(folders).map((folder) => (
                <option key={folder.id} value={folder.id}>
                  {folder.path}
                </option>
              ))}
            </select>
          </span>
        </label>
      </div>
      <footer className="sheet-foot">
        <div className="sheet-actions">
          <button className="button plain" onClick={() => call("licences")}>
            {t("Open-source licences")}
          </button>
          <span className="spacer" />
          <button className="button primary" onClick={onClose}>
            {t("Done")}
          </button>
        </div>
      </footer>
    </Sheet>
  );
}
