// What needs no GNOME Shell, so that test/snip-logic.js can check it alone.

// The words of tesseract's TSV, in reading order. scale and origin turn its pixels into places on the screen.
export function words(tsv, scale = 1, {x = 0, y = 0} = {}) {
  return tsv.split('\n').map(row => row.split('\t'))
    .filter(cells => cells[0] === '5' && cells[11]?.trim() && Number(cells[10]) > 20)
    .map(([, page, block, paragraph, line, , left, top, width, height, , text]) => ({
      text: text.trim(),
      line: [page, block, paragraph, line].join('.'),
      x: x + left / scale, y: y + top / scale, width: width / scale, height: height / scale,
    }));
}

// shortcut: a space between all words, which Chinese and Japanese do not use; when someone reads those often.
export function join(list) {
  return list.map((word, i) => (i === 0 ? '' : word.line === list[i - 1].line ? ' ' : '\n') + word.text).join('');
}

const gap = (value, start, size) => Math.max(0, start - value, value - start - size);

// The word that a drag means, also from the space between two of them: the line matters more than the column.
export function nearest(list, x, y) {
  let best = -1, least = Infinity;
  list.forEach((word, i) => {
    const cost = gap(y, word.y, word.height) * 20 + gap(x, word.x, word.width);
    if (cost < least) [best, least] = [i, cost];
  });
  return best;
}

export function formats({red, green, blue}) {
  const [r, g, b] = [red, green, blue].map(value => value / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), range = max - min, light = (max + min) / 2;
  let hue = 0;
  if (range) hue = max === r ? ((g - b) / range + 6) % 6 : max === g ? (b - r) / range + 2 : (r - g) / range + 4;
  const saturation = range ? range / (1 - Math.abs(2 * light - 1)) : 0;
  return {
    HEX: `#${[red, green, blue].map(value => value.toString(16).padStart(2, '0')).join('')}`.toUpperCase(),
    RGB: `rgb(${red}, ${green}, ${blue})`,
    HSL: `hsl(${Math.round(hue * 60) % 360}, ${Math.round(saturation * 100)}%, ${Math.round(light * 100)}%)`,
  };
}

export function box(points) {
  const xs = points.map(([x]) => x), ys = points.map(([, y]) => y);
  const x = Math.min(...xs), y = Math.min(...ys);
  return {x, y, width: Math.max(...xs) - x, height: Math.max(...ys) - y};
}

export const inside = (rect, x, y) => x >= rect.x && y >= rect.y && x < rect.x + rect.width && y < rect.y + rect.height;
