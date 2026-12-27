// What the storage (../store.py) sends and takes.

export type Folder = { id: number; name: string; kind: "folder" | "smart"; query: string | null; parentId: number | null; noteCount: number; path: string };
export type Tag = { name: string; count: number };
export type Counts = { all: number; pinned: number; today: number; week: number; checklists: number; attachments: number; deleted: number };
export type Activity = { start: string; end: string; created: number[]; modified: number[] };
export type Bootstrap = { folders: Folder[]; tags: Tag[]; counts: Counts; activity: Activity };

export type NoteRow = {
  id: number;
  identifier: string;
  title: string;
  folder: string;
  folderId: number;
  created: number;
  modified: number;
  pinned: boolean;
  deleted: number | null;
  attachmentCount: number;
  bodyPreview: string;
  tags: string[];
  thumb: string | null;
  wordCount: number;
  charCount: number;
  checklist: { done: number; total: number } | null;
};

export type View =
  | { kind: "library" | "all" | "pinned" | "today" | "week" | "checklists" | "attachments" | "deleted" }
  | { kind: "folder"; folderId: number }
  | { kind: "tag"; tag: string }
  | { kind: "search"; query: string }
  | { kind: "day"; day: string; field: "created" | "modified" };

export type NotePage = { items: NoteRow[]; nextCursor: number | null; total: number };

export type Run = { text: string; bold?: true; italic?: true; underlined?: true; strikethrough?: true; highlight?: true; monospaced?: true; link?: string };
export type Block = {
  style: "title" | "heading" | "subheading" | "body" | "quote" | "monospaced" | "bulleted" | "dashed" | "numbered" | "checklist" | "table" | "image" | "file" | "divider";
  runs?: Run[];
  rows?: Run[][][];
  indent?: number;
  checked?: boolean;
  start?: number;
  file?: string;
  name?: string;
  mime?: string;
  size?: number;
};

export type Attachment = { id: string; name: string; mime: string; size: number };

/** A note without its text, as every save returns it. */
export type About = NoteRow & {
  attachments: Attachment[];
  links: { url: string; title: string }[];
  outline: { level: number; text: string; blockIndex: number }[];
  backlinks: { identifier: string; title: string; folder: string }[];
};
export type NoteDetail = About & { blocks: Block[] };

export type Settings = {
  defaultFolder: number;
  listStyle: "list" | "gallery";
  density: "comfortable" | "compact";
  noteFont: "system" | "serif" | "mono";
  showThumbnails: boolean;
  theme: "system" | "light" | "dark";
};

export type SavedSearch = { id: string; name: string; query: string };

export type Place = { view: View; note: string | null };
export type Tab = {
  id: string;
  /** Where the tab has been; "at" is where it is. */
  places: Place[];
  at: number;
  /** A text file from the disk, in place of the notes. */
  file?: { path: string; name: string; dirty: boolean };
  title?: string;
  cursor?: [number, number];
  scroll?: number;
};
export type Session = { tabs: Tab[]; active: string; sidebar: boolean; inspector: boolean; sort: Sort };
export type Sort = "modified" | "created" | "title";

export type TextFile = { path: string; name: string; encoding: string; eol: string; text: string; base: string | null; dirty: boolean; conflict: "missing" | "changed" | null };
