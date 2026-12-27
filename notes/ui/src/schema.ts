// The text of a note for the editor: a title and, below it, a flat list of blocks, as in Apple Notes.
import { Schema, type Attrs, type DOMOutputSpec, type Mark, type Node, type NodeSpec } from "prosemirror-model";
import { tableNodes } from "prosemirror-tables";
import { fileUrl } from "./bridge";
import { fileSize } from "./format";
import type { Block, Run } from "./types";

export const MAX_INDENT = 8;
const deeper = (from: number) => Array.from({ length: MAX_INDENT + 1 - from }, (_, index) => ` n${from + index}`).join("");

// The browser counts numbered lists: each level is a counter, and every item ends the lists inside it.
function itemStyle({ kind, indent, start }: Attrs) {
  if (kind !== "numbered") return `--indent:${indent};counter-reset:${deeper(indent)}`;
  return `--indent:${indent};counter-reset:${start ? ` n${indent} ${start - 1}` : ""}${deeper(indent + 1) || (start ? "" : " none")};counter-increment:n${indent}`;
}

const text = (name: string, tag: string, more: Partial<NodeSpec> = {}): NodeSpec => ({
  content: "inline*",
  group: "block",
  defining: true,
  toDOM: () => [tag, { class: `block ${name}` }, 0],
  ...more,
});

const listKind = (element: HTMLElement) => {
  const list = element.parentElement;
  let indent = -1;
  for (let up: HTMLElement | null = element; up; up = up.parentElement) if (/^[UO]L$/.test(up.tagName)) indent++;
  const box = element.querySelector(":scope > input[type=checkbox], :scope > label > input[type=checkbox]");
  const checked = box?.hasAttribute("checked") || element.getAttribute("data-checked") === "true";
  const kind = box || element.hasAttribute("data-checked") ? "checklist" : list?.tagName === "OL" ? "numbered" : "bulleted";
  const start = kind === "numbered" && list!.firstElementChild === element ? Number(list!.getAttribute("start")) || null : null;
  return { kind, indent: Math.min(MAX_INDENT, Math.max(0, indent)), checked, start: start === 1 ? null : start };
};

export const schema = new Schema({
  nodes: {
    doc: { content: "title block*" },
    title: { content: "inline*", defining: true, toDOM: () => ["h1", { class: "block title" }, 0] },
    body: text("body", "div", { parseDOM: [{ tag: "p" }, { tag: "div", priority: 10 }] }),
    heading: text("heading", "h2", { parseDOM: [{ tag: "h1" }, { tag: "h2" }] }),
    subheading: text("subheading", "h3", { parseDOM: ["h3", "h4", "h5", "h6"].map((tag) => ({ tag })) }),
    quote: text("quote", "div", { toDOM: () => ["blockquote", { class: "block quote" }, 0], parseDOM: [{ tag: "blockquote" }] }),
    monospaced: text("monospaced", "pre", { content: "text*", marks: "", code: true, parseDOM: [{ tag: "pre", preserveWhitespace: "full" }] }),
    item: {
      content: "inline*",
      group: "block",
      defining: true,
      attrs: { kind: { default: "bulleted" }, indent: { default: 0 }, checked: { default: false }, start: { default: null } },
      parseDOM: [
        { tag: "div[data-item]", priority: 60, contentElement: ".text", getAttrs: (element) => JSON.parse(element.getAttribute("data-item")!) },
        { tag: "li", getAttrs: listKind },
      ],
      toDOM: ({ attrs }) => {
        const props = { class: `block item ${attrs.kind}${attrs.checked ? " done" : ""}`, style: itemStyle(attrs), "data-item": JSON.stringify(attrs), "data-indent": attrs.indent };
        const content: DOMOutputSpec = ["div", { class: "text" }, 0];
        if (attrs.kind !== "checklist") return ["div", props, content];
        return ["div", props, ["button", { class: `check${attrs.checked ? " on" : ""}`, contenteditable: "false", role: "checkbox", "aria-checked": String(attrs.checked), tabindex: "-1" }], content];
      },
    },
    image: {
      group: "block",
      atom: true,
      draggable: true,
      attrs: { file: {}, name: { default: "" } },
      parseDOM: [{ tag: "figure[data-image]", getAttrs: (element) => JSON.parse(element.getAttribute("data-image")!) }],
      toDOM: ({ attrs }) => ["figure", { class: "figure image", "data-image": JSON.stringify(attrs), "data-open": attrs.file }, ["img", { src: fileUrl(attrs.file), alt: attrs.name, draggable: "false" }]],
    },
    file: {
      group: "block",
      atom: true,
      draggable: true,
      attrs: { file: {}, name: { default: "" }, mime: { default: "" }, size: { default: 0 } },
      parseDOM: [{ tag: "div[data-file]", getAttrs: (element) => JSON.parse(element.getAttribute("data-file")!) }],
      toDOM: ({ attrs }) => [
        "div",
        { class: `file-card ${attrs.mime.split("/")[0]}`, "data-file": JSON.stringify(attrs), "data-open": attrs.file },
        ["span", { class: "file-icon" }],
        ["span", { class: "file-name" }, attrs.name],
        ["span", { class: "file-meta" }, fileSize(attrs.size)],
      ],
    },
    divider: { group: "block", parseDOM: [{ tag: "hr" }], toDOM: () => ["div", { class: "divider" }, ["hr"]] },
    ...tableNodes({ tableGroup: "block", cellContent: "inline*", cellAttributes: {} }),
    hard_break: { inline: true, group: "inline", selectable: false, parseDOM: [{ tag: "br" }], toDOM: () => ["br"] },
    text: { group: "inline" },
  },
  marks: {
    link: {
      attrs: { href: {} },
      inclusive: false,
      parseDOM: [{ tag: "a[href]", getAttrs: (element) => (LINK.test(element.getAttribute("href")!) ? { href: element.getAttribute("href") } : false) }],
      toDOM: ({ attrs }) => ["a", { href: attrs.href, class: attrs.href.startsWith("note:") ? "note-link" : null, "data-url": attrs.href }, 0],
    },
    bold: { parseDOM: [{ tag: "strong" }, { tag: "b", getAttrs: (element) => element.style.fontWeight !== "normal" && null }, { style: "font-weight", getAttrs: (value) => /^(bold(er)?|[6-9]\d\d)$/.test(value) && null }], toDOM: () => ["strong", 0] },
    italic: { parseDOM: [{ tag: "i" }, { tag: "em" }, { style: "font-style=italic" }], toDOM: () => ["em", 0] },
    underlined: { parseDOM: [{ tag: "u" }], toDOM: () => ["u", 0] },
    strikethrough: { parseDOM: [{ tag: "s" }, { tag: "del" }, { tag: "strike" }], toDOM: () => ["s", 0] },
    highlight: { parseDOM: [{ tag: "mark" }], toDOM: () => ["mark", 0] },
    code: { code: true, parseDOM: [{ tag: "code" }, { tag: "kbd" }], toDOM: () => ["code", 0] },
  },
});

/** The addresses a note may point to. Everything else pasted in stays as plain text. */
export const LINK = /^(https?:\/\/|mailto:|tel:|note:[\w-]+$)/i;

const { nodes, marks } = schema;
const TEXT_STYLES = ["title", "body", "heading", "subheading", "quote", "monospaced"];

// A node and a mark cannot share a name.
const markOf = (name: string) => marks[name === "monospaced" ? "code" : name];

function toInline(runs: Run[] = [], breaks = true): Node[] {
  return runs.flatMap(({ text, ...format }) => {
    const style = Object.entries(format).flatMap(([name, value]) => (value && markOf(name) ? [markOf(name).create(name === "link" ? { href: value } : null)] : []));
    const parts = breaks ? text.split("\n") : [text];
    return parts.flatMap((part, index) => [...(index ? [nodes.hard_break.create()] : []), ...(part ? [schema.text(part, breaks ? style : [])] : [])]);
  });
}

function toNode(block: Block): Node {
  const { style, runs, indent = 0, checked = false, start = null } = block;
  if (style === "table") {
    const row = (cells: Run[][], header: boolean) => nodes.table_row.create(null, cells.map((cell) => (header ? nodes.table_header : nodes.table_cell).create(null, toInline(cell))));
    return nodes.table.create(null, block.rows!.map((cells, index) => row(cells, index === 0)));
  }
  if (style === "image") return nodes.image.create({ file: block.file, name: block.name });
  if (style === "file") return nodes.file.create({ file: block.file, name: block.name, mime: block.mime, size: block.size });
  if (style === "divider") return nodes.divider.create();
  if (TEXT_STYLES.includes(style)) return nodes[style].create(null, toInline(runs, style !== "monospaced"));
  return nodes.item.create({ kind: style, indent: Math.min(MAX_INDENT, indent), checked, start }, toInline(runs));
}

export function toDoc(blocks: Block[]): Node {
  const list = blocks.map(toNode);
  if (list[0]?.type !== nodes.title) list.unshift(nodes.title.create(null, list[0]?.type === nodes.body || list[0]?.type === nodes.heading ? list.shift()!.content : null));
  return nodes.doc.create(null, list.map((node, index) => (index && node.type === nodes.title ? nodes.heading.create(null, node.content) : node)));
}

function fromInline(node: Node): Run[] {
  const runs: Run[] = [];
  let last: { run: Run; marks: readonly Mark[] } | null = null;
  node.forEach((child) => {
    const text = child.isText ? child.text! : "\n";
    if (last && (!child.isText || sameMarks(last.marks, child.marks))) return void (last.run.text += text);
    const run: Run = { text };
    for (const mark of child.marks) (run as Record<string, unknown>)[mark.type === marks.code ? "monospaced" : mark.type.name] = mark.type === marks.link ? mark.attrs.href : true;
    runs.push(run);
    last = { run, marks: child.marks };
  });
  return runs;
}

const sameMarks = (a: readonly Mark[], b: readonly Mark[]) => a.length === b.length && a.every((mark, index) => mark.eq(b[index]));

// The editor keeps the blocks that did not change, so only the ones that did are converted again.
const converted = new WeakMap<Node, Block>();

function toBlock(node: Node): Block {
  const name = node.type.name;
  if (name === "table") {
    const rows: Run[][][] = [];
    node.forEach((row) => {
      const cells: Run[][] = [];
      row.forEach((cell) => void cells.push(fromInline(cell)));
      rows.push(cells);
    });
    return { style: "table", rows };
  }
  if (name === "image" || name === "file") return { style: name, ...node.attrs } as Block;
  if (name === "divider") return { style: "divider" };
  if (name !== "item") return { style: name as Block["style"], runs: fromInline(node) };
  const { kind, indent, checked, start } = node.attrs;
  return { style: kind, runs: fromInline(node), ...(indent && { indent }), ...(kind === "checklist" && { checked }), ...(start && { start }) };
}

export function toBlocks(doc: Node): Block[] {
  const blocks: Block[] = [];
  doc.forEach((node) => {
    let block = converted.get(node);
    if (!block) converted.set(node, (block = toBlock(node)));
    blocks.push(block);
  });
  return blocks;
}
