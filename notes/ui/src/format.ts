// Dates the way Apple Notes shows them: sections by recency, short times today.
import { locale, t } from "./i18n";
import type { Sort } from "./types";

const DAY = 86400000;
const startOfDay = (date: Date) => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
const daysAgo = (value: number, now: Date) => Math.round((startOfDay(now) - startOfDay(new Date(value))) / DAY);
const time = (value: number) => new Date(value).toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" });
const capital = (text: string) => text.charAt(0).toLocaleUpperCase(locale) + text.slice(1);

export function dateSection(value: number, now = new Date()): string {
  const days = daysAgo(value, now);
  if (days <= 0) return t("Today");
  if (days === 1) return t("Yesterday");
  if (days < 7) return t("Previous 7 Days");
  if (days < 30) return t("Previous 30 Days");
  const date = new Date(value);
  if (date.getFullYear() === now.getFullYear()) return capital(date.toLocaleDateString(locale, { month: "long" }));
  return String(date.getFullYear());
}

/** Groups rows in order; pinned rows lead when the view shows them. */
export function groupRows<T extends { modified: number; created: number; pinned: boolean }>(rows: T[], options: { sort: Sort; pinnedFirst: boolean }, now = new Date()): { title: string; rows: T[] }[] {
  const groups: { title: string; rows: T[] }[] = [];
  const push = (title: string, row: T) => {
    const last = groups[groups.length - 1];
    if (last && last.title === title) last.rows.push(row);
    else groups.push({ title, rows: [row] });
  };
  if (options.pinnedFirst) for (const row of rows) if (row.pinned) push(t("Pinned"), row);
  for (const row of rows) {
    if (options.pinnedFirst && row.pinned) continue;
    push(options.sort === "title" ? t("Sort by Title") : dateSection(options.sort === "created" ? row.created : row.modified, now), row);
  }
  return groups;
}

export function shortDate(value: number, now = new Date()): string {
  const days = daysAgo(value, now);
  if (days <= 0) return time(value);
  if (days === 1) return t("Yesterday");
  if (days < 7) return capital(new Date(value).toLocaleDateString(locale, { weekday: "long" }));
  return new Date(value).toLocaleDateString(locale, { day: "numeric", month: "numeric", year: "2-digit" });
}

/** "September 30, 2026 at 8:12 PM", the stamp above a note. */
export const longDate = (value: number) => t("{day} at {time}", { day: new Date(value).toLocaleDateString(locale, { month: "long", day: "numeric", year: "numeric" }), time: time(value) });

/** "Sep 4, 2026, 11:58 PM", for narrow columns. */
export const mediumDate = (value: number) => new Date(value).toLocaleString(locale, { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });

export function fileSize(bytes: number) {
  const units = ["bytes", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1000 && unit < units.length - 1) {
    value /= 1000;
    unit++;
  }
  return `${unit ? value.toLocaleString(locale, { maximumFractionDigits: value < 10 ? 1 : 0 }) : value} ${units[unit]}`;
}

export const isoDay = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
