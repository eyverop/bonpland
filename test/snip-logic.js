// gjs -m test/snip-logic.js
import {box, formats, inside, join, nearest, words} from '../extension/snip/logic.js';

const same = (got, want) => {
  if (JSON.stringify(got) !== JSON.stringify(want)) throw new Error(`${JSON.stringify(got)} instead of ${JSON.stringify(want)}`);
};
const row = (line, left, top, text, sure = 90) => [5, 1, 1, 1, line, 1, left, top, 40, 20, sure, text].join('\t');
const found = words(['level\tpage', '4\t1\t1\t1\t1\t0\t0\t0\t9\t9\t-1\t', row(1, 0, 0, 'Hello'), row(1, 60, 0, 'world'), row(2, 0, 40, 'again'), row(2, 60, 40, '~', 3), row(2, 60, 40, ' ')].join('\n'), 2, {x: 100, y: 10});
same(found.map(({text, x, y, width, height}) => [text, x, y, width, height]), [['Hello', 100, 10, 20, 10], ['world', 130, 10, 20, 10], ['again', 100, 30, 20, 10]]);
same(join(found), 'Hello world\nagain');
same(join([]), '');
same([nearest(found, 0, 0), nearest(found, 900, 14), nearest(found, 900, 34), nearest([], 0, 0)], [0, 1, 2, -1]);
same(formats({red: 255, green: 69, blue: 58}), {HEX: '#FF453A', RGB: 'rgb(255, 69, 58)', HSL: 'hsl(3, 100%, 61%)'});
same([formats({red: 0, green: 0, blue: 0}).HSL, formats({red: 255, green: 255, blue: 255}).HSL, formats({red: 10, green: 132, blue: 255}).HSL], ['hsl(0, 0%, 0%)', 'hsl(0, 0%, 100%)', 'hsl(210, 100%, 52%)']);
same(box([[5, 9], [1, 12], [3, 2]]), {x: 1, y: 2, width: 4, height: 10});
same([inside({x: 0, y: 0, width: 2, height: 2}, 1, 1), inside({x: 0, y: 0, width: 2, height: 2}, 2, 1)], [true, false]);
print('logic ok');
