// What typing does in a note: Markdown shortcuts, lists, tags and addresses that light up, pasting and dropping.
import { baseKeymap, chainCommands, exitCode, toggleMark } from "prosemirror-commands";
import { dropCursor } from "prosemirror-dropcursor";
import { gapCursor } from "prosemirror-gapcursor";
import { closeHistory, history, redo, undo } from "prosemirror-history";
import { InputRule, inputRules, textblockTypeInputRule, undoInputRule } from "prosemirror-inputrules";
import { keymap } from "prosemirror-keymap";
import type { MarkType, Node, NodeType } from "prosemirror-model";
import { AllSelection, EditorState, Plugin, PluginKey, TextSelection, type Command, type Transaction } from "prosemirror-state";
import { insertPoint } from "prosemirror-transform";
import { goToNextCell, isInTable, tableEditing } from "prosemirror-tables";
import { Decoration, DecorationSet, type EditorView } from "prosemirror-view";
import { LINK, MAX_INDENT, schema } from "./schema";
import type { Block } from "./types";

const { nodes, marks } = schema;
const LISTS = ["bulleted", "dashed", "numbered", "checklist"];

/** Turns the chosen lines into another style; a list style that is already there goes back to plain text. */
export function setStyle(style: Block["style"]): Command {
  return (state, dispatch) => {
    const { from, to } = state.selection;
    const tr = state.tr;
    const lines: { node: Node; pos: number }[] = [];
    state.doc.nodesBetween(from, to, (node, pos, parent) => {
      if (node.isTextblock && parent === state.doc && node.type !== nodes.title) lines.push({ node, pos });
      return node === state.doc;
    });
    if (!lines.length) return false;
    const isList = LISTS.includes(style);
    const all = lines.every(({ node }) => (isList ? node.attrs.kind === style : node.type.name === style));
    const target = all ? "body" : style;
    for (const { node, pos } of lines) {
      const start = tr.mapping.map(pos);
      if (LISTS.includes(target)) tr.setBlockType(start + 1, start + 1, nodes.item, { kind: target, indent: node.attrs.indent ?? 0, checked: false, start: null });
      else tr.setBlockType(start + 1, start + 1, nodes[target]);
    }
    dispatch?.(tr.scrollIntoView());
    return true;
  };
}

export function currentStyle(state: EditorState): Block["style"] {
  const { $from } = state.selection;
  const node = $from.depth ? $from.node(1) : state.doc;
  return node.type === nodes.item ? node.attrs.kind : (node.type.name as Block["style"]);
}

const changeIndent = (by: number): Command => (state, dispatch) => {
  const tr = state.tr;
  let found = false;
  state.doc.nodesBetween(state.selection.from, state.selection.to, (node, pos) => {
    if (node.type !== nodes.item) return node === state.doc;
    found = true;
    const indent = Math.min(MAX_INDENT, Math.max(0, node.attrs.indent + by));
    if (indent !== node.attrs.indent) tr.setNodeMarkup(pos, null, { ...node.attrs, indent });
    return false;
  });
  if (found && tr.docChanged) dispatch?.(tr);
  return found;
};

const toBody: Command = (state, dispatch) => {
  const { $from } = state.selection;
  dispatch?.(state.tr.setBlockType($from.pos, $from.pos, nodes.body).scrollIntoView());
  return true;
};

const enter: Command = (state, dispatch) => {
  const { $from, $to, empty } = state.selection;
  const node = $from.parent;
  if (!$from.sameParent($to)) return false;
  if (node.type === nodes.monospaced) {
    // The second empty line leaves the box, as in most editors.
    if (empty && $from.parentOffset === node.content.size && node.textContent.endsWith("\n")) {
      if (dispatch) {
        const tr = state.tr.delete($from.pos - 1, $from.pos);
        const after = $from.after() - 1;
        tr.insert(after, nodes.body.create());
        dispatch(tr.setSelection(TextSelection.create(tr.doc, after + 1)).scrollIntoView());
      }
      return true;
    }
    dispatch?.(state.tr.insertText("\n").scrollIntoView());
    return true;
  }
  if (node.type !== nodes.item && node.type !== nodes.quote) return false;
  if (!node.content.size) return node.attrs.indent ? changeIndent(-1)(state, dispatch) : toBody(state, dispatch);
  if (dispatch) {
    const tr = state.tr.deleteSelection();
    tr.split(tr.selection.from, 1, [{ type: node.type, attrs: { ...node.attrs, checked: false, start: null } }]);
    dispatch(tr.scrollIntoView());
  }
  return true;
};

const backspace: Command = (state, dispatch) => {
  const { $cursor } = state.selection as TextSelection;
  if (!$cursor || $cursor.parentOffset || $cursor.depth !== 1) return false;
  const { type, attrs } = $cursor.parent;
  if (type === nodes.title || type === nodes.body) return false;
  return attrs.indent ? changeIndent(-1)(state, dispatch) : toBody(state, dispatch);
};

const toggleChecked: Command = (state, dispatch) => {
  const tr = state.tr;
  state.doc.nodesBetween(state.selection.from, state.selection.to, (node, pos) => {
    if (node.attrs.kind === "checklist") tr.setNodeMarkup(pos, null, { ...node.attrs, checked: !node.attrs.checked });
  });
  if (!tr.docChanged) return false;
  dispatch?.(tr);
  return true;
};

const lineBreak: Command = (state, dispatch) => {
  if (state.selection.$from.parent.type === nodes.monospaced) return enter(state, dispatch);
  dispatch?.(state.tr.replaceSelectionWith(nodes.hard_break.create()).scrollIntoView());
  return true;
};

export const insertTable: Command = (state, dispatch) => {
  if (isInTable(state)) return false;
  const row = (type: NodeType) => nodes.table_row.create(null, [type.createAndFill()!, type.createAndFill()!]);
  if (dispatch) dispatch(insertBlocks(state.tr, [nodes.table.create(null, [row(nodes.table_header), row(nodes.table_cell), row(nodes.table_cell)])], 3));
  return true;
};

/** Puts whole blocks after the line of the cursor, or in its place if it is empty, and leaves a line below to go on. */
export function insertBlocks(tr: Transaction, list: Node[], inside = 0, at?: number) {
  const $at = tr.doc.resolve(at ?? tr.selection.to);
  const line = $at.depth ? $at.node(1) : null;
  const blank = line?.type === nodes.body && !line.content.size;
  let pos = !$at.depth ? Math.max($at.pos, tr.doc.firstChild!.nodeSize) : blank ? $at.before(1) : $at.after(1);
  if (blank) tr.delete(pos, $at.after(1));
  pos = insertPoint(tr.doc, pos, list[0].type) ?? tr.doc.content.size;
  tr.insert(pos, list);
  const end = pos + list.reduce((size, node) => size + node.nodeSize, 0);
  if (end === tr.doc.content.size) tr.insert(end, nodes.body.create());
  return tr.setSelection(TextSelection.near(tr.doc.resolve(inside ? pos + inside : end + 1))).scrollIntoView();
}

// Tags and addresses are plain text that lights up. Each change looks again only at the lines it touched.
const URL_TEXT = /https?:\/\/[^\s<>"]*[^\s<>".,;:!?'")\]}]/g;
const TAG_TEXT = /(?<![\p{L}\p{N}_&/#])#([\p{L}\p{N}_-]*[\p{L}][\p{L}\p{N}_-]*)/gu;

function scan(line: Node, pos: number): Decoration[] {
  if (line.type === nodes.monospaced) return [];
  let text = "";
  line.forEach((child) => void (text += child.isText && !child.marks.some((mark) => mark.type === marks.link || mark.type === marks.code) ? child.text : " ".repeat(child.nodeSize)));
  const found: Decoration[] = [];
  text = text.replace(URL_TEXT, (url, index) => (found.push(Decoration.inline(pos + 1 + index, pos + 1 + index + url.length, { class: "url", "data-url": url })), " ".repeat(url.length)));
  for (const match of text.matchAll(TAG_TEXT)) found.push(Decoration.inline(pos + 1 + match.index, pos + 1 + match.index + match[0].length, { class: "hashtag", "data-tag": match[1] }));
  return found;
}

function scanRange(doc: Node, from: number, to: number, each: (line: Node, pos: number) => void) {
  doc.nodesBetween(from, to, (node, pos) => {
    if (node.isTextblock) each(node, pos);
    return !node.isTextblock;
  });
}

const lights = new Plugin<DecorationSet>({
  state: {
    init: (_, { doc }) => {
      const all: Decoration[] = [];
      scanRange(doc, 0, doc.content.size, (line, pos) => all.push(...scan(line, pos)));
      return DecorationSet.create(doc, all);
    },
    apply(tr, set) {
      if (!tr.docChanged) return set;
      set = set.map(tr.mapping, tr.doc);
      const lines = new Map<number, Node>();
      tr.mapping.maps.forEach((map, index) => {
        const rest = tr.mapping.slice(index + 1);
        map.forEach((_from, _to, from, to) => {
          const size = tr.doc.content.size;
          scanRange(tr.doc, Math.max(0, Math.min(size, rest.map(from, -1)) - 1), Math.min(size, rest.map(to, 1) + 1), (line, pos) => lines.set(pos, line));
        });
      });
      for (const [pos, line] of lines) set = set.remove(set.find(pos, pos + line.nodeSize)).add(tr.doc, scan(line, pos));
      return set;
    },
  },
  props: {
    decorations(state) {
      return this.getState(state);
    },
  },
});

/** The text after ">>" or "[[", to choose the note to link to. */
export type Mention = { from: number; to: number; query: string } | null;
export const mentions = new PluginKey<Mention>("mentions");
const mentionPlugin = new Plugin<Mention>({
  key: mentions,
  state: {
    init: () => null,
    apply(tr, before, _old, state) {
      if (tr.getMeta(mentions) === "close") return null;
      if (!tr.docChanged) return before && tr.selection.from === before.to ? before : null;
      const { $cursor } = state.selection as TextSelection;
      if (!$cursor || $cursor.parent.type.spec.code) return null;
      const match = /(?:>>|\[\[)([^\n\ufffc]{0,40})$/.exec($cursor.parent.textBetween(0, $cursor.parentOffset, undefined, "\ufffc"));
      if (!match || (!before && match[1])) return null;
      return { from: $cursor.pos - match[0].length, to: $cursor.pos, query: match[1] };
    },
  },
});

const markRule = (pattern: RegExp, mark: MarkType) =>
  new InputRule(pattern, (state, match, start, end) => {
    const [all, before, inner] = match;
    const from = start + before.length;
    const $from = state.doc.resolve(from);
    if (!$from.parent.type.allowsMarkType(mark) || state.doc.rangeHasMark(from, end, marks.code)) return null;
    const open = (all.length - before.length - inner.length) / 2; // the last character is not in the document yet
    const close = open - 1;
    const tr = state.tr.delete(end - close, end).delete(from, from + open);
    return tr.addMark(from, from + inner.length, mark.create()).removeStoredMark(mark);
  });

const itemRule = (pattern: RegExp, attrs: (match: RegExpMatchArray) => object) =>
  new InputRule(pattern, (state, match, start, end) => {
    const $start = state.doc.resolve(start);
    const { type, attrs: old } = $start.parent;
    if ($start.depth !== 1 || (type !== nodes.body && type !== nodes.item)) return null;
    const next = { indent: 0, checked: false, start: null, ...(type === nodes.item && { indent: old.indent }), ...attrs(match) };
    return state.tr.delete(start, end).setBlockType(start, start, nodes.item, next);
  });

const rules = inputRules({
  rules: [
    textblockTypeInputRule(/^##\s$/, nodes.subheading),
    textblockTypeInputRule(/^#\s$/, nodes.heading),
    textblockTypeInputRule(/^>\s$/, nodes.quote),
    textblockTypeInputRule(/^```$/, nodes.monospaced),
    itemRule(/^(?:-\s?)?\[([ xX]?)\]\s$/, (match) => ({ kind: "checklist", checked: /x/i.test(match[1]) })),
    itemRule(/^[*•]\s$/, () => ({ kind: "bulleted" })),
    itemRule(/^-\s$/, () => ({ kind: "dashed" })),
    itemRule(/^(\d{1,4})[.)]\s$/, (match) => ({ kind: "numbered", start: Number(match[1]) > 1 ? Number(match[1]) : null })),
    new InputRule(/^(?:---|___|\*\*\*)$/, (state, _match, start, end) => {
      const $start = state.doc.resolve(start);
      return $start.depth === 1 && $start.parent.type === nodes.body ? insertBlocks(state.tr.delete(start, end), [nodes.divider.create()], 0, start) : null;
    }),
    markRule(/(^|[^*])\*\*([^*\s](?:[^*]*[^*\s])?)\*\*$/, marks.bold),
    markRule(/(^|[^*])\*([^*\s](?:[^*]*[^*\s])?)\*$/, marks.italic),
    markRule(/(^|[\s(])_([^_\s](?:[^_]*[^_\s])?)_$/, marks.italic),
    markRule(/(^|[^~])~~([^~\s](?:[^~]*[^~\s])?)~~$/, marks.strikethrough),
    markRule(/(^|[^=])==([^=\s](?:[^=]*[^=\s])?)==$/, marks.highlight),
    markRule(/(^|[^`])`([^`]+)`$/, marks.code),
  ],
});

const tab: Command = (state, dispatch) => {
  if (state.selection.$from.depth > 1) return goToNextCell(1)(state, dispatch) || addRow(state, dispatch);
  if (changeIndent(1)(state, dispatch)) return true;
  dispatch?.(state.tr.insertText("\t").scrollIntoView());
  return true;
};

const addRow: Command = (state, dispatch) => {
  const { $from } = state.selection;
  const table = $from.node(1);
  const row = nodes.table_row.create(null, Array.from({ length: table.lastChild!.childCount }, () => nodes.table_cell.create()));
  const tr = state.tr.insert($from.after(1) - 1, row);
  dispatch?.(tr.setSelection(TextSelection.near(tr.doc.resolve($from.after(1) + 1))).scrollIntoView());
  return true;
};

// The first Ctrl+A takes the line of a table or box; here it is always the whole note.
const selectAll: Command = (state, dispatch) => (dispatch?.(state.tr.setSelection(new AllSelection(state.doc))), true);

export const plugins = [
  rules,
  keymap({
    Enter: enter,
    "Shift-Enter": lineBreak,
    "Mod-Enter": exitCode,
    Backspace: chainCommands(undoInputRule, backspace),
    Tab: tab,
    "Shift-Tab": (state, dispatch) => (state.selection.$from.depth > 1 ? goToNextCell(-1)(state, dispatch) : changeIndent(-1)(state, dispatch)) || true,
    "Mod-a": selectAll,
    "Mod-z": undo,
    "Mod-y": redo,
    "Shift-Mod-z": redo,
    "Mod-b": toggleMark(marks.bold),
    "Mod-i": toggleMark(marks.italic),
    "Mod-u": toggleMark(marks.underlined),
    "Shift-Mod-x": toggleMark(marks.strikethrough),
    "Shift-Mod-e": toggleMark(marks.highlight),
    "Shift-Mod-h": setStyle("heading"),
    "Shift-Mod-j": setStyle("subheading"),
    "Shift-Mod-b": setStyle("body"),
    "Shift-Mod-m": setStyle("monospaced"),
    "Shift-Mod-l": setStyle("checklist"),
    "Shift-Mod-u": toggleChecked,
    "Mod-'": setStyle("quote"),
    "Mod-]": changeIndent(1),
    "Mod-[": changeIndent(-1),
  }),
  keymap(baseKeymap),
  history(),
  dropCursor({ color: "var(--gold)", width: 2 }),
  gapCursor(),
  tableEditing(),
  lights,
  mentionPlugin,
];

/** Lists from other programs keep their text in paragraphs; here an item is one line. */
export function cleanHtml(html: string) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  for (const child of doc.querySelectorAll("li > p, li > div, td > p, th > p, td > div, th > div, blockquote > p")) child.replaceWith(...child.childNodes, ...(child.nextElementSibling && !child.nextElementSibling.matches("ul, ol") ? [doc.createElement("br")] : []));
  for (const extra of doc.querySelectorAll("style, script, title, meta, link")) extra.remove();
  return doc.body.innerHTML;
}

/** An address pasted over chosen words links them. */
export function pasteLink(view: EditorView, text: string) {
  const { from, to, empty } = view.state.selection;
  if (empty || !LINK.test(text.trim()) || /\s/.test(text.trim()) || !view.state.selection.$from.sameParent(view.state.selection.$to)) return false;
  view.dispatch(closeHistory(view.state.tr).addMark(from, to, marks.link.create({ href: text.trim() })));
  return true;
}
