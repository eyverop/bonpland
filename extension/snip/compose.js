// gjs -m compose.js SCALE PATH STROKE...: a PNG comes in, and goes out cut along PATH and with the strokes over it.
// It is a program of its own because reading and writing a PNG of a whole screen would stop GNOME Shell for a moment.
import Cairo from 'cairo';
import {programArgs} from 'system';
import {paint, trace} from './strokes.js';

const [scale, path, ...strokes] = programArgs.map(argument => JSON.parse(argument));
const image = Cairo.ImageSurface.createFromPNG('/dev/stdin');
const surface = new Cairo.ImageSurface(Cairo.Format.ARGB32, image.getWidth(), image.getHeight());
const cr = new Cairo.Context(surface);
cr.save();
cr.scale(scale, scale);
if (path) {
  trace(cr, path);
  cr.closePath();
  cr.clip();
}
cr.identityMatrix();
cr.setSourceSurface(image, 0, 0);
cr.paint();
cr.restore();
cr.scale(scale, scale);
strokes.forEach(stroke => paint(cr, stroke));
cr.$dispose();
surface.flush();
surface.writeToPNG('/dev/stdout');
