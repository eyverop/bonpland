// The interface in English, Spanish and Chinese. The English text is the key.
let language: "en" | "es" | "zh" = "en";

export function setLanguage(tag: string) {
  const short = tag.slice(0, 2).toLowerCase();
  language = short === "es" || short === "zh" ? short : "en";
  document.documentElement.lang = language === "zh" ? "zh-CN" : language;
}

export function t(text: string, values: Record<string, string | number> = {}): string {
  const found = language === "en" ? text : (WORDS[text]?.[language === "es" ? 0 : 1] ?? text);
  return found.replace(/\{(\w+)\}/g, (all, name) => (name in values ? String(values[name]) : all));
}

const WORDS: Record<string, [string, string]> = {
  // Top
  Close: ["Cerrar", "关闭"],
  "Compare with the original": ["Comparar con el original", "与原图比较"],
  Revert: ["Volver al original", "复原"],
  Undo: ["Deshacer", "撤销"],
  Redo: ["Rehacer", "重做"],
  Draw: ["Dibujar", "绘图"],
  Save: ["Guardar", "保存"],
  "Save as a copy…": ["Guardar una copia…", "存储为副本…"],
  "Save options": ["Opciones para guardar", "保存选项"],
  "Open…": ["Abrir…", "打开…"],
  "Open a picture": ["Abre una imagen", "打开图片"],
  // Tabs
  Crop: ["Recortar", "裁剪"],
  Enhance: ["Mejorar", "增强"],
  Repair: ["Reparar", "修复"],
  Stylize: ["Estilo", "风格"],
  // Crop
  Straighten: ["Enderezar", "拉直"],
  Rotate: ["Girar", "旋转"],
  "Rotate left": ["Girar a la izquierda", "向左旋转"],
  "Rotate right": ["Girar a la derecha", "向右旋转"],
  "Flip horizontally": ["Voltear en horizontal", "水平翻转"],
  "Flip vertically": ["Voltear en vertical", "垂直翻转"],
  "Aspect ratio": ["Proporción", "长宽比"],
  Freeform: ["Libre", "自由"],
  Original: ["Original", "原始"],
  Square: ["Cuadrado", "方形"],
  "Instagram story": ["Historia de Instagram", "Instagram 快拍"],
  "Instagram post": ["Publicación de Instagram", "Instagram 帖子"],
  "Facebook post": ["Publicación de Facebook", "Facebook 帖子"],
  "X cover": ["Portada de X", "X 封面"],
  "LinkedIn cover": ["Portada de LinkedIn", "LinkedIn 封面"],
  "LinkedIn post": ["Publicación de LinkedIn", "LinkedIn 帖子"],
  // Enhance
  "Auto enhance": ["Mejora automática", "自动增强"],
  Intensity: ["Intensidad", "强度"],
  Light: ["Luz", "光线"],
  Brightness: ["Brillo", "亮度"],
  Exposure: ["Exposición", "曝光"],
  Contrast: ["Contraste", "对比度"],
  Highlights: ["Luces", "高光"],
  Shadows: ["Sombras", "阴影"],
  Vignette: ["Viñeta", "晕影"],
  Color: ["Color", "颜色"],
  Saturation: ["Saturación", "饱和度"],
  Warmth: ["Calidez", "色温"],
  Tint: ["Matiz", "色调"],
  Relight: ["Iluminar de nuevo", "重新打光"],
  "Add a light": ["Añadir una luz", "添加光源"],
  "Light {n}": ["Luz {n}", "光源 {n}"],
  "Remove this light": ["Quitar esta luz", "移除此光源"],
  Softness: ["Suavidad", "柔和度"],
  "Darken the rest": ["Oscurecer el resto", "压暗其余部分"],
  Background: ["Fondo", "背景"],
  Keep: ["Dejar", "保留"],
  Blur: ["Desenfocar", "模糊"],
  Remove: ["Quitar", "移除"],
  "Change color": ["Cambiar color", "更改颜色"],
  "Another color": ["Otro color", "其他颜色"],
  // Repair
  "Remove objects": ["Quitar objetos", "移除物体"],
  "Brush size": ["Tamaño del pincel", "画笔大小"],
  "Circle or brush over the area you want to remove.": ["Rodea o pinta la zona que quieres quitar.", "圈出或涂抹要移除的区域。"],
  "Removing…": ["Quitando…", "正在移除…"],
  "Looking at the picture…": ["Mirando la imagen…", "正在分析图片…"],
  // Stylize
  Filters: ["Filtros", "滤镜"],
  More: ["Más", "更多"],
  Less: ["Menos", "收起"],
  Punch: ["Impacto", "鲜明"],
  Golden: ["Dorado", "金色"],
  Radiate: ["Radiante", "明亮"],
  "Warm Contrast": ["Contraste cálido", "暖色对比"],
  Calm: ["Calma", "宁静"],
  "Cool Light": ["Luz fría", "冷光"],
  "Vivid Cool": ["Frío intenso", "鲜明冷色"],
  "Dramatic Cool": ["Frío dramático", "反差冷色"],
  Rose: ["Rosa", "玫瑰"],
  Film: ["Película", "胶片"],
  Faded: ["Desvaído", "褪色"],
  Sepia: ["Sepia", "棕褐"],
  Mono: ["Mono", "单色"],
  Silver: ["Plata", "银色"],
  Noir: ["Noir", "黑白"],
  // Drawing
  Pen: ["Bolígrafo", "钢笔"],
  Highlighter: ["Marcador", "荧光笔"],
  Eraser: ["Borrador", "橡皮擦"],
  Thickness: ["Grosor", "粗细"],
  Done: ["Listo", "完成"],
  // Bottom
  "Fit in the window": ["Ajustar a la ventana", "适合窗口"],
  Fit: ["Ajustar", "适合"],
  Zoom: ["Zoom", "缩放"],
  "Zoom in": ["Acercar", "放大"],
  "Zoom out": ["Alejar", "缩小"],
  // Questions and notices
  Cancel: ["Cancelar", "取消"],
  "Save the changes to “{name}”?": ["¿Guardar los cambios de «{name}»?", "要保存对“{name}”的更改吗？"],
  "If you don’t save them, they will be lost.": ["Si no los guardas, se perderán.", "如果不保存，更改将会丢失。"],
  "Don’t Save": ["No guardar", "不保存"],
  Saved: ["Guardado", "已保存"],
  "This picture could not be opened.": ["No se pudo abrir esta imagen.", "无法打开此图片。"],
  "The picture was not saved: {why}": ["La imagen no se guardó: {why}", "图片未保存：{why}"],
  "Another program changed this file. Save your edit as a copy.": [
    "Otro programa cambió este archivo. Guarda tu edición como copia.",
    "其他程序更改了此文件。请将你的编辑存储为副本。",
  ],
  "Something went wrong: {why}": ["Algo falló: {why}", "出错了：{why}"],
  "Download what this needs?": ["¿Descargar lo que hace falta?", "要下载所需文件吗？"],
  "It is {size} and only once. It works on this computer, and your pictures never leave it.": [
    "Son {size} y solo una vez. Funciona en este equipo y tus imágenes nunca salen de él.",
    "大小为 {size}，只需下载一次。它在这台电脑上运行，你的图片不会离开电脑。",
  ],
  Download: ["Descargar", "下载"],
  "Downloading… {done} of {all}": ["Descargando… {done} de {all}", "正在下载… {done} / {all}"],
  "There is no connection. Everything else still works.": ["No hay conexión. Todo lo demás sigue funcionando.", "没有网络连接。其他功能仍可使用。"],
  "The download was damaged. Try again.": ["La descarga llegó dañada. Inténtalo de nuevo.", "下载的文件已损坏，请重试。"],
  "There is not enough space on the disk.": ["No hay espacio suficiente en el disco.", "磁盘空间不足。"],
};
