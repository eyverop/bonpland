// How a mark looks. The screen and compose.js share it, so that the saved image is what was drawn.
import Cairo from 'cairo';

export const tools = {
  pen: {width: 4, alpha: 1},
  highlighter: {width: 20, alpha: 0.4},
  lasso: {width: 2, alpha: 1},
};

export function trace(cr, points) {
  const [first, ...rest] = points;
  let [x, y] = first;
  cr.moveTo(x, y);
  for (const [i, [nextX, nextY]] of rest.entries()) { // curves through the middle of each pair, so that no corner shows
    const last = i === rest.length - 1;
    const endX = last ? nextX : (x + nextX) / 2, endY = last ? nextY : (y + nextY) / 2;
    cr.curveTo(x, y, x, y, endX, endY);
    [x, y] = [nextX, nextY];
  }
  if (!rest.length) cr.lineTo(x, y); // a dot
}

export function paint(cr, {tool, colour, points}) {
  const {width, alpha} = tools[tool];
  cr.setSourceRGBA(...[1, 3, 5].map(i => parseInt(colour.slice(i, i + 2), 16) / 255), alpha);
  cr.setLineWidth(width);
  cr.setLineCap(Cairo.LineCap.ROUND);
  cr.setLineJoin(Cairo.LineJoin.ROUND);
  trace(cr, points);
  cr.stroke();
}
