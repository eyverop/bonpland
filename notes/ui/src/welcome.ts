// The first note, and proof of everything a note can hold.
import { language } from "./i18n";
import type { Block, Run } from "./types";

const TEXT = {
  en: {
    title: "Welcome to Notes",
    intro: ["Just type. ", "There is nothing to save", ": close the window whenever you like, and it opens again exactly as you left it."],
    keys: "Write it as you think it",
    table: [["Type", "To get"], ["# and a space", "A heading"], ["- or * and a space", "A list"], ["[] and a space", "A checklist"], ["**text**", "Bold"], [">> or [[", "A link to another note"], ["#word", "A tag"]],
    try: "Try it",
    items: ["Open this window", "Open another tab with Ctrl+T", "Find anything with Ctrl+K", "Drop a picture here"],
    end: "Text files open here too, in their own tab, and their unsaved changes also wait for you.",
    tag: "#welcome",
  },
  es: {
    title: "Bienvenida a Notes",
    intro: ["Solo escribe. ", "No hay nada que guardar", ": cierra la ventana cuando quieras y se abrirá tal como la dejaste."],
    keys: "Escríbelo como lo piensas",
    table: [["Escribe", "Y sale"], ["# y un espacio", "Un encabezado"], ["- o * y un espacio", "Una lista"], ["[] y un espacio", "Una lista de tareas"], ["**texto**", "Negrita"], [">> o [[", "Un enlace a otra nota"], ["#palabra", "Una etiqueta"]],
    try: "Pruébalo",
    items: ["Abrir esta ventana", "Abrir otra pestaña con Ctrl+T", "Encontrar lo que sea con Ctrl+K", "Soltar una imagen aquí"],
    end: "Los archivos de texto también se abren aquí, en su propia pestaña, y sus cambios sin guardar te esperan igual.",
    tag: "#bienvenida",
  },
  zh: {
    title: "欢迎使用 Notes",
    intro: ["直接输入即可。", "无需存储", "：随时关闭窗口，再次打开时一切如旧。"],
    keys: "随想随写",
    table: [["输入", "得到"], ["# 加空格", "小标题"], ["- 或 * 加空格", "列表"], ["[] 加空格", "核对清单"], ["**文字**", "粗体"], [">> 或 [[", "指向其他备忘录的链接"], ["#词语", "标签"]],
    try: "试一试",
    items: ["打开此窗口", "按 Ctrl+T 打开新标签页", "按 Ctrl+K 查找任何内容", "将图片拖到这里"],
    end: "文本文件也可以在这里以单独的标签页打开，未存储的更改同样会为您保留。",
    tag: "#欢迎",
  },
};

export function welcome(): Block[] {
  const text = TEXT[language];
  const plain = (value: string): Run[] => [{ text: value }];
  return [
    { style: "title", runs: plain(text.title) },
    { style: "body", runs: [{ text: text.intro[0] }, { text: text.intro[1], bold: true }, { text: text.intro[2] }] },
    { style: "heading", runs: plain(text.keys) },
    { style: "table", rows: text.table.map((row, index) => row.map((cell, column) => [index && !column ? { text: cell, monospaced: true as const } : { text: cell }])) },
    { style: "heading", runs: plain(text.try) },
    ...text.items.map((item, index): Block => ({ style: "checklist", checked: !index, runs: plain(item) })),
    { style: "body", runs: [] },
    { style: "body", runs: plain(text.end) },
    { style: "body", runs: plain(text.tag) },
  ];
}
