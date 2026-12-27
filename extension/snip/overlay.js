// What the snipping bar shows: the frozen screen, the bar, and what is drawn, read or picked over it.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Cairo from 'cairo';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Glass} from './glass.js';
import {box, formats, inside, nearest} from './logic.js';
import {paint, tools, trace} from './strokes.js';
import {isDesktop} from '../widgets.js';

Gio._promisify(Shell.Screenshot.prototype, 'pick_color');

const colours = {Red: '#ff453a', Yellow: '#ffd60a', Green: '#30d158', Blue: '#0a84ff', White: '#ffffff', Black: '#1c1c1e'};
const modes = [['rectangle', 'Rectangle'], ['freeform', 'Freeform'], ['window', 'Window'], ['screen', 'Full screen']];
const arrows = {[Clutter.KEY_Left]: [-1, 0], [Clutter.KEY_Right]: [1, 0], [Clutter.KEY_Up]: [0, -1], [Clutter.KEY_Down]: [0, 1]};
const loupe = 132, zoom = 11; // the magnifier, and how many times larger it shows a pixel

export class Overlay {
  constructor(snip, shot) {
    this._snip = snip;
    this._shot = shot;
    this._mode = 'rectangle';
    this._records = false;
    this._state = 'choose'; // then 'mark', 'read' or 'colour'
    this._unit = St.ThemeContext.get_for_stage(global.stage).scale_factor;
    this._monitor = Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor;
    this._windows = Main.overview.visible ? [] : global.get_window_actors()
      .filter(({meta_window: window}) => window.showing_on_its_workspace() && !window.skip_taskbar && !isDesktop(window))
      .map(actor => ({actor, rect: actor.meta_window.get_frame_rect()})).reverse();

    const full = {width: global.stage.width, height: global.stage.height};
    this.actor = new St.Widget({name: 'bonpland-snip', reactive: true, can_focus: true, accessible_name: 'Snipping', ...full});
    this._shade = new St.Widget({style_class: 'bonpland-snip-shade', opacity: 0, ...full});
    this._bright = new Clutter.Actor({visible: false}); // the chosen part, over the shade
    this._cut = new St.DrawingArea({visible: false}); // the shade again, around a freeform
    this._layer = new Clutter.Actor(); // strokes or words
    this._border = new St.Widget({style_class: 'bonpland-snip-border', visible: false});
    this._canvas = new Clutter.Actor({reactive: true, ...full});
    this._tip = new St.Label({style_class: 'bonpland-snip-tip', opacity: 0});
    for (const child of [new Clutter.Actor({content: shot.content, ...full}), this._shade, this._bright, this._cut, this._layer, this._border, this._canvas, this._tip])
      this.actor.add_child(child);
    this._cut.connect('repaint', area => this._paintCut(area));

    this._canvas.connect('button-press-event', (_, event) => this._press(...event.get_coords()));
    this._canvas.connect('motion-event', (_, event) => this._move(...event.get_coords()));
    this._canvas.connect('button-release-event', (_, event) => this._release(...event.get_coords()));
    this._canvas.connect('touch-event', (_, event) => this._touch(event));
    this.actor.connect('key-press-event', (_, event) => this._key(event));

    Main.layoutManager.emit('system-modal-opened'); // open menus are already in the picture
    Main.uiGroup.add_child(this.actor);
    this._modal = Main.pushModal(this.actor, {actionMode: Shell.ActionMode.SYSTEM_MODAL});
    this._point(true);
    this._showBar();
    this._shade.ease({opacity: 255, duration: 120, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
  }

  close(now = false) {
    if (!this._modal) return;
    this._letGo();
    this._point(false);
    Main.popModal(this._modal);
    this._modal = null;
    this._snip.overlay = null;
    if (this._tipTimer) GLib.source_remove(this._tipTimer);
    this.actor.reactive = this._canvas.reactive = false;
    if (now) this.actor.destroy();
    else this.actor.ease({opacity: 0, duration: 100, mode: Clutter.AnimationMode.EASE_OUT_QUAD, onComplete: () => this.actor.destroy()});
  }

  _point(cross) {
    if (this._canvas.set_cursor_type) this._canvas.set_cursor_type(cross ? Clutter.CursorType.CROSSHAIR : Clutter.CursorType.INHERIT);
    else global.display.set_cursor(cross ? Meta.Cursor.CROSSHAIR : Meta.Cursor.DEFAULT);
  }

  // The bar ---------------------------------------------------------------------------------------------------------

  _button(icon, name, clicked, properties = {}) {
    const button = new St.Button({style_class: 'bonpland-snip-button', can_focus: true, track_hover: true, accessible_name: name,
      child: typeof icon === 'string' ? new St.Icon({gicon: this._snip.icon(icon)}) : icon, ...properties});
    const dim = () => button.opacity = button.reactive ? 255 : 90;
    button.connect('notify::reactive', dim);
    dim();
    button.connect('clicked', () => {
      this.actor.grab_key_focus(); // the arrows are for the picture again
      clicked(button);
    });
    const tip = () => button.hover || button.has_key_focus() ? this._say(name, button) : this._say(null);
    button.connect('notify::hover', tip);
    button.connect('key-focus-in', tip);
    button.connect('key-focus-out', tip);
    return button;
  }

  _textButton(text, clicked, properties) {
    return this._button(new St.Label({text, y_align: Clutter.ActorAlign.CENTER}), text, clicked, properties);
  }

  _line() {
    return new St.Widget({style_class: 'bonpland-snip-line', y_align: Clutter.ActorAlign.CENTER});
  }

  _segment(items, chosen, choose) {
    const segment = new St.BoxLayout({style_class: 'bonpland-snip-segment'});
    for (const [icon, name] of items) segment.add_child(this._button(icon, name, () => choose(icon), {toggle_mode: true, checked: icon === chosen}));
    return segment;
  }

  _showBar() {
    const mode = ([icon, name]) => this._button(icon, name, () => this._choose(icon), {
      toggle_mode: icon !== 'screen', checked: icon === this._mode,
      reactive: !(this._records && icon === 'freeform') && !(icon === 'window' && !this._windows.length),
    });
    this._build([
      this._segment([['snip', 'Snip'], ['record', 'Record']], this._records ? 'record' : 'snip', kind => {
        this._records = kind === 'record';
        this._choose(modes.some(([name]) => name === this._mode) && !(this._records && this._mode === 'freeform') ? this._mode : 'rectangle');
      }),
      this._line(),
      ...modes.map(mode),
      this._line(),
      ...[['colour', 'Colour picker'], ['text', 'Text extractor']].map(mode),
      this._line(),
      this._button('close', 'Close', () => this.close()),
    ]);
  }

  _build(children, near = null) {
    this._say(null);
    if (this._bar) {
      global.focus_manager.remove_group(this._bar);
      this._bar.destroy();
    }
    const first = !this._bar;
    this._bar = new St.Widget({style_class: 'bonpland-snip-bar', reactive: true, layout_manager: new Clutter.BinLayout(), accessible_name: 'Tools'});
    const row = new St.BoxLayout({style_class: 'bonpland-snip-row'});
    children.forEach(child => row.add_child(child));
    this._bar.add_child(row);
    this.actor.insert_child_below(this._bar, this._tip);
    global.focus_manager.add_group(this._bar);
    const [, , width, height] = this._bar.get_preferred_size();
    this._place(this._bar, width, height, near);
    this._glaze(this._bar, width, height);
    if (first) {
      this._bar.set({opacity: 0, translation_y: -10 * this._unit});
      this._bar.ease({opacity: 255, translation_y: 0, duration: 160, mode: Clutter.AnimationMode.EASE_OUT_CUBIC});
    }
  }

  _glaze(actor, width, height) {
    const look = this._snip.settings;
    if (!look.get_boolean('liquid-glass')) return; // the plain dark bar
    try {
      const glass = new Glass(this._shot.content, {blur: look.get_int('glass-blur') * 0.5 * this._unit, tint: look.get_string('glass-style') === 'tinted' ? 0.68 : 0.42});
      glass.shape(width, height, Math.min(height / 2, 24 * this._unit));
      glass.aim(actor.x, actor.y);
      actor.insert_child_at_index(glass.actor, 0);
    } catch (error) { // the style without it is a plain dark bar
      logError(error, 'bonpland: no glass');
    }
  }

  // At the top of the monitor, or next to what was taken.
  _place(actor, width, height, near) {
    const {x, y, width: across, height: down} = this._monitor, space = 12 * this._unit;
    const top = y + Main.panel.height + space;
    let left = x + (across - width) / 2, at = top;
    if (near) {
      left = near.x + (near.width - width) / 2;
      if (near.y + near.height + space + height + space < y + down) at = near.y + near.height + space;
      else if (near.y - space - height > top) at = near.y - space - height;
    }
    actor.set_position(Math.round(Math.min(Math.max(left, x + space), x + across - width - space)), Math.round(at));
  }

  _say(text, button = null) {
    if (this._tipTimer) GLib.source_remove(this._tipTimer);
    this._tipTimer = 0;
    if (!text) return this._tip.ease({opacity: 0, duration: 80});
    this._tip.text = text;
    const [, , width] = this._tip.get_preferred_size();
    const [x] = button ? button.get_transformed_position() : [this._bar.x];
    if (Number.isNaN(x)) return; // a new button under the pointer, which has no place yet
    this._tip.set_position(Math.round(x + ((button ?? this._bar).width - width) / 2), Math.round(this._bar.y + this._bar.height + 8 * this._unit));
    this._tip.ease({opacity: 255, duration: 80});
    if (!button) this._tipTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1600, () => {
      this._tipTimer = 0;
      this._say(null);
      return GLib.SOURCE_REMOVE;
    });
  }

  _choose(mode) {
    this._mode = mode;
    this._mark(null);
    this._shade.visible = mode !== 'colour';
    this._showLoupe(mode === 'colour');
    if (mode === 'screen') return this._take(this._monitor);
    this._showBar();
    if (mode === 'window') this._hover(this._windows[0]);
  }

  // The part of the screen that is chosen ---------------------------------------------------------------------------

  _mark(rect, source = this._shot) {
    this._rect = rect;
    this._bright.visible = this._border.visible = !!rect;
    if (!rect) return;
    if (this._bright.content !== source.content) {
      const [, width, height] = source.content.get_preferred_size();
      this._bright.set({content: source.content, x: source.x, y: source.y,
        width: source === this._shot ? global.stage.width : width / source.scale, height: source === this._shot ? global.stage.height : height / source.scale});
    }
    this._bright.set_clip(rect.x - source.x, rect.y - source.y, rect.width, rect.height);
    const line = 2 * this._unit;
    this._border.set({x: rect.x - line, y: rect.y - line, width: rect.width + 2 * line, height: rect.height + 2 * line});
  }

  _hover(window) {
    this._window = window;
    this._mark(window?.rect ?? null);
  }

  _hold(drag) {
    this._drag = drag;
    this._grab = global.stage.grab(this._canvas); // the drag goes on over the bar
  }

  _letGo() {
    this._grab?.dismiss();
    this._grab = this._drag = null;
  }

  _touch(event) {
    const types = {[Clutter.EventType.TOUCH_BEGIN]: '_press', [Clutter.EventType.TOUCH_UPDATE]: '_move', [Clutter.EventType.TOUCH_END]: '_release'};
    const step = types[event.type()];
    return step ? this[step](...event.get_coords()) : Clutter.EVENT_PROPAGATE;
  }

  _press(x, y) {
    [x, y] = [Math.floor(x), Math.floor(y)];
    if (this._drag) return Clutter.EVENT_STOP;
    this.actor.grab_key_focus();
    if (this._state !== 'choose' && this._state !== 'waiting' && !inside(this._area, x, y)) {
      this._finish();
    } else if (this._state === 'mark') {
      this._hold({x, y});
      if (this._tool !== 'eraser') this._stroke = this._newStroke({tool: this._tool, colour: this._colours[this._tool], points: [[x - this._rect.x, y - this._rect.y]]});
      this._move(x, y);
    } else if (this._state === 'read') {
      this._hold({x, y, from: nearest(this._words, x, y)});
      this._select(0, -1);
    } else if (this._state === 'choose' && this._mode === 'colour') {
      this._pick(x, y);
    } else if (this._state === 'choose') {
      this._hold({x, y});
      if (this._mode === 'freeform') this._stroke = this._newStroke({tool: 'lasso', colour: '#ffffff', points: [[x, y]]});
      if (this._mode !== 'window') this._bar.ease({opacity: 0, duration: 80});
    }
    return Clutter.EVENT_STOP;
  }

  _move(x, y) {
    [x, y] = [Math.floor(x), Math.floor(y)];
    const drag = this._drag;
    if (this._state === 'choose' && this._mode === 'colour') this._aim(x, y);
    else if (this._state === 'choose' && this._mode === 'window') this._hover(this._windows.find(({rect}) => inside(rect, x, y)));
    if (!drag) return Clutter.EVENT_PROPAGATE;
    if (this._state === 'mark' && this._tool === 'eraser') this._eraseTo(x, y);
    else if (this._stroke) this._grow(this._state === 'mark' ? [x - this._rect.x, y - this._rect.y] : [x, y]);
    else if (this._state === 'read') this._selectTo(x, y);
    else if (this._mode === 'rectangle' || this._mode === 'text') this._mark({x: Math.min(x, drag.x), y: Math.min(y, drag.y), width: Math.abs(x - drag.x), height: Math.abs(y - drag.y)});
    return Clutter.EVENT_STOP;
  }

  _release(x, y) {
    if (!this._drag) return Clutter.EVENT_STOP;
    this._move(x, y);
    this._letGo();
    const stroke = this._stroke;
    this._stroke = null;
    if (this._state === 'mark') {
      if (stroke) this._keep([...this._strokes, stroke]);
    } else if (this._state === 'read') {
      if (this._chosen.length && this._snip.copiesText) this._copyText(this._chosen);
    } else if (stroke) {
      stroke.area.destroy();
      const rect = box(stroke.points);
      if (rect.width > 4 && rect.height > 4) this._take(rect, stroke.points.map(([a, b]) => [a - rect.x, b - rect.y]));
      else this._bar.ease({opacity: 255, duration: 80});
    } else if (this._mode === 'window') {
      if (this._window) this._takeWindow();
    } else if (this._rect?.width > 4 && this._rect.height > 4) {
      this._take(this._rect);
    } else { // a click
      this._mark(null);
      this._bar.ease({opacity: 255, duration: 80});
    }
    return Clutter.EVENT_STOP;
  }

  _takeWindow() {
    const {actor, rect} = this._window;
    let source;
    try { // the whole window, also what is under others
      const {x, y} = actor.meta_window.get_buffer_rect();
      source = {content: actor.paint_to_content(null), scale: actor.get_resource_scale(), x, y};
    } catch { // it closed meanwhile
    }
    this._take(rect, null, source?.content ? source : this._shot);
  }

  _take({x, y, width, height}, path = null, source = this._shot) {
    const rect = {x, y, width, height};
    if (this._mode === 'text') return this._read(rect);
    if (this._records) {
      this.close(true);
      const right = Math.min(x + width, global.stage.width), bottom = Math.min(y + height, global.stage.height);
      return this._snip.record({x: Math.max(x, 0), y: Math.max(y, 0), width: right - Math.max(x, 0), height: bottom - Math.max(y, 0)});
    }
    this._taken = this._snip.take(source, rect, path);
    this._state = 'mark';
    this._area = rect;
    this._mark(rect, source);
    if (path) {
      this._path = path;
      this._cut.set({visible: true, ...rect});
      this._border.hide();
    }
    this._strokes = [];
    this._history = [];
    this._drawn = false;
    this._tool = 'pen';
    this._colours = {pen: colours.Red, highlighter: colours.Yellow};
    this._layer.set_position(x, y);
    this._layer.set_clip(0, 0, width, height);
    this._showMarkBar();
    this._taken.stored.then(() => this._modal && this._say('Copied and saved'), () => {}); // the service tells about the error
  }

  _paintCut(area) {
    const cr = area.get_context(), [width, height] = area.get_surface_size();
    cr.setSourceRGBA(0, 0, 0, 0.42); // as the shade around it
    cr.setFillRule(Cairo.FillRule.EVEN_ODD);
    cr.rectangle(0, 0, width, height);
    trace(cr, this._path);
    cr.closePath();
    cr.fill();
    trace(cr, this._path);
    cr.closePath();
    cr.setSourceRGBA(1, 1, 1, 0.95);
    cr.setLineWidth(2 * this._unit);
    cr.stroke();
    cr.$dispose();
  }

  // Marks over a snip -----------------------------------------------------------------------------------------------

  _showMarkBar() {
    const tool = ([icon, name]) => this._button(icon, name, () => {
      this._tool = icon;
      this._showMarkBar();
    }, {toggle_mode: true, checked: icon === this._tool});
    const colour = ([name, value]) => this._button(new St.Widget({style_class: 'bonpland-snip-colour', style: `background-color: ${value};`}), name, () => {
      this._colours[this._tool] = value;
      this._showMarkBar();
    }, {style_class: 'bonpland-snip-button bonpland-snip-swatch', toggle_mode: true, checked: this._colours[this._tool] === value, reactive: this._tool !== 'eraser'});
    this._undo = this._button('undo', 'Undo', () => this._back(), {reactive: this._history.length > 0});
    this._build([
      ...[['pen', 'Pen'], ['highlighter', 'Highlighter'], ['eraser', 'Eraser']].map(tool),
      this._undo,
      this._line(),
      ...Object.entries(colours).map(colour),
      this._line(),
      this._button('copy', 'Copy', () => this._apply('Copied')),
      this._button('save', 'Save', () => this._apply('Saved')),
      this._button('done', 'Done', () => this._finish(), {style_class: 'bonpland-snip-button bonpland-snip-done'}),
    ], this._area);
  }

  // Each stroke is an actor as large as itself: drawing one never paints the others, or the whole screen, again.
  _newStroke(stroke) {
    stroke.area = new St.DrawingArea();
    stroke.area.connect('repaint', area => {
      const cr = area.get_context();
      cr.translate(-stroke.x, -stroke.y);
      paint(cr, stroke);
      cr.$dispose();
    });
    this._layer.add_child(stroke.area);
    return stroke;
  }

  _grow(point) {
    const {points, area, tool} = this._stroke, [x, y] = points.at(-1);
    if (points.length === 1 || Math.hypot(point[0] - x, point[1] - y) >= 2) points.push(point);
    const around = box(points), room = tools[tool].width;
    this._stroke.x = around.x - room;
    this._stroke.y = around.y - room;
    area.set({x: around.x - room, y: around.y - room, width: around.width + 2 * room, height: around.height + 2 * room});
    area.queue_repaint();
  }

  _keep(strokes) {
    this._history.push(this._strokes);
    this._setStrokes(strokes);
  }

  _setStrokes(strokes) {
    this._strokes = strokes;
    this._drawn = true;
    this._layer.get_children().forEach(area => area.visible = strokes.some(stroke => stroke.area === area));
    this._undo.reactive = this._history.length > 0;
  }

  _eraseTo(x, y) { // everything on the way, also when the pointer jumps
    const {x: fromX, y: fromY} = this._drag, steps = Math.ceil(Math.hypot(x - fromX, y - fromY) / 4);
    for (let i = 0; i <= steps; i++) this._erase(fromX + (x - fromX) * i / (steps || 1) - this._rect.x, fromY + (y - fromY) * i / (steps || 1) - this._rect.y);
    Object.assign(this._drag, {x, y});
  }

  _erase(x, y) {
    const left = this._strokes.filter(({points, tool}) => !points.some(([a, b], i) => {
      const [c, d] = points[i + 1] ?? [a, b], length = Math.hypot(c - a, d - b) || 1;
      const along = Math.min(Math.max(((x - a) * (c - a) + (y - b) * (d - b)) / length ** 2, 0), 1);
      return Math.hypot(a + along * (c - a) - x, b + along * (d - b) - y) < tools[tool].width / 2 + 6;
    }));
    if (left.length === this._strokes.length) return;
    if (!this._drag.erased) this._history.push(this._strokes); // one drag, one step back
    this._drag.erased = true;
    this._setStrokes(left);
  }

  _back() {
    if (this._history.length) this._setStrokes(this._history.pop());
  }

  async _apply(done = null) {
    if (this._drawn) {
      this._drawn = false;
      await this._snip.finish(this._taken, this._strokes).catch(error => this._snip._failed('The marks could not be saved', error));
    }
    if (done && this._modal) this._say(done);
  }

  _finish() {
    if (this._state === 'mark') this._apply();
    this.close();
  }

  // Text ------------------------------------------------------------------------------------------------------------

  async _read(rect) {
    this._state = 'waiting';
    this._mark(rect);
    this._build([new St.Label({style_class: 'bonpland-snip-note', text: 'Reading the text…', y_align: Clutter.ActorAlign.CENTER}), this._button('close', 'Close', () => this.close())], rect);
    let problem = 'No text found';
    try {
      this._words = await this._snip.read(this._shot, rect);
    } catch (error) {
      this._words = [];
      problem = error.message;
      console.error(`bonpland: ${problem}`);
    }
    if (!this._modal) return;
    if (!this._words.length) {
      this._state = 'choose';
      this._mark(null);
      this._showBar();
      return this._say(problem);
    }
    this._state = 'read';
    this._area = rect;
    this._chosen = [];
    for (const {x, y, width, height, text} of this._words) {
      const word = new St.Widget({style_class: 'bonpland-snip-word', accessible_name: text, x: x - 2, y: y - 2, width: width + 4, height: height + 4});
      this._layer.add_child(word);
    }
    this._build([
      this._textButton('Copy', () => this._copyText(this._chosen), {reactive: false}),
      this._textButton('Copy all', () => this._copyText(this._words)),
      this._line(),
      this._textButton('Copy automatically', button => this._snip.copiesText = button.checked, {toggle_mode: true, checked: this._snip.copiesText}),
      this._line(),
      this._button('done', 'Done', () => this.close(), {style_class: 'bonpland-snip-button bonpland-snip-done'}),
    ], rect);
    this._copy = this._bar.get_last_child().get_first_child();
    if (this._snip.copiesText) this._copyText(this._words);
  }

  _select(from, to) {
    this._chosen = this._words.slice(from, to + 1);
    this._layer.get_children().forEach((word, i) => word[i >= from && i <= to ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('selected'));
    this._copy.reactive = this._chosen.length > 0;
  }

  _selectTo(x, y) {
    const {from, x: startX, y: startY} = this._drag;
    if (Math.hypot(x - startX, y - startY) < 3) return;
    const to = nearest(this._words, x, y);
    this._select(Math.min(from, to), Math.max(from, to));
  }

  _copyText(list) {
    this._snip.copy(this._snip.join(list));
    this._say(list.length === 1 ? 'Copied 1 word' : `Copied ${list.length} words`);
  }

  // Colours ---------------------------------------------------------------------------------------------------------

  _showLoupe(show) {
    this._loupe?.destroy();
    this._loupe = null;
    if (!show) return;
    const size = loupe * this._unit;
    this._loupe = new St.Widget({style_class: 'bonpland-snip-loupe', width: size, height: size});
    this._lens = new Glass(this._shot.content, {zoom: zoom * this._shot.scale});
    const ring = 3 * this._unit;
    this._lens.shape(size - 2 * ring, size - 2 * ring, size / 2 - ring);
    this._lens.actor.set_position(ring, ring);
    this._loupe.add_child(this._lens.actor);
    this._value = new St.Label({style_class: 'bonpland-snip-value'});
    for (const [colour, line] of [['rgba(0, 0, 0, 0.7)', 2], ['white', 1]]) { // around the pixel, so that it is seen over any colour
      const at = (size - zoom) / 2 - line * this._unit, side = zoom + 2 * line * this._unit;
      this._loupe.add_child(new St.Widget({style: `border: 1px solid ${colour};`, x: at, y: at, width: side, height: side}));
    }
    this._loupe.add_child(this._value);
    this.actor.add_child(this._loupe);
    const [x, y] = global.get_pointer();
    this._aim(x, y);
  }

  async _aim(x, y) {
    this._at = [x, y];
    const {_monitor: monitor, _unit: unit} = this, size = loupe * unit, room = 22 * unit;
    const back = (0.5 - this._lens.actor.width / 2 / zoom) / this._shot.scale; // from the middle of the pixel to the edge of the glass
    this._lens.aim(x + back, y + back);
    this._loupe.set_position(x + room + size > monitor.x + monitor.width ? x - room - size : x + room, y + room + size + 40 * unit > monitor.y + monitor.height ? y - room - size - 40 * unit : y + room);
    if (this._asking) return; // one question at a time; the last place is asked below
    this._asking = true;
    const value = await this._colour(x, y);
    this._asking = false;
    if (!this._loupe || !this._modal || this._state !== 'choose') return;
    if (this._at[0] !== x || this._at[1] !== y) return this._aim(...this._at);
    this._value.text = formats(value).HEX;
    this._value.set_position(Math.round((size - this._value.get_preferred_size()[2]) / 2), size + 8 * unit);
  }

  async _colour(x, y) {
    const [colour] = await new Shell.Screenshot().pick_color(x, y);
    return colour;
  }

  async _pick(x, y) {
    this._state = 'waiting';
    const all = formats(await this._colour(x, y));
    if (!this._modal) return;
    this._showLoupe(false);
    this._state = 'colour';
    this._snip.copy(all.HEX);
    const swatch = new St.Widget({style_class: 'bonpland-snip-sample', style: `background-color: ${all.HEX};`, y_align: Clutter.ActorAlign.CENTER});
    this._area = {x, y, width: 1, height: 1};
    this._build([swatch, ...Object.values(all).map(text => this._textButton(text, () => {
      this._snip.copy(text);
      this._say(`Copied ${text}`);
    })), this._button('done', 'Done', () => this.close(), {style_class: 'bonpland-snip-button bonpland-snip-done'})], this._area);
    this._say(`Copied ${all.HEX}`);
  }

  // Keys ------------------------------------------------------------------------------------------------------------

  _key(event) {
    const key = event.get_key_symbol(), modifiers = event.get_state();
    const control = modifiers & Clutter.ModifierType.CONTROL_MASK, letter = key < 0x80 ? String.fromCharCode(key).toLowerCase() : null;
    const enter = key === Clutter.KEY_Return || key === Clutter.KEY_KP_Enter;
    if (key === Clutter.KEY_Escape) {
      if (this._state === 'mark') this._finish();
      else this.close();
    } else if (key === Clutter.KEY_Tab && this.actor.has_key_focus()) {
      this._bar.navigate_focus(null, St.DirectionType.TAB_FORWARD, false);
    } else if (!this.actor.has_key_focus() && global.focus_manager.navigate_from_event(event)) {
      return Clutter.EVENT_STOP;
    } else if (this._state === 'mark') {
      if (control && letter === 'z') this._back();
      else if (control && letter === 'c') this._apply('Copied');
      else if (control && letter === 's') this._apply('Saved');
      else if (enter) this._finish();
      else return Clutter.EVENT_PROPAGATE;
    } else if (this._state === 'read') {
      if (control && letter === 'c') this._copyText(this._chosen.length ? this._chosen : this._words);
      else if (control && letter === 'a') this._select(0, this._words.length - 1);
      else if (enter) this.close();
      else return Clutter.EVENT_PROPAGATE;
    } else if (this._state === 'choose' && arrows[key]) {
      this._step(arrows[key], modifiers);
    } else if (this._state === 'choose' && enter) {
      if (this._mode === 'colour') this._pick(...this._at);
      else if (this._mode === 'window' && this._window) this._takeWindow();
      else if (this._rect) this._take(this._rect);
    } else {
      return Clutter.EVENT_PROPAGATE;
    }
    return Clutter.EVENT_STOP;
  }

  // The arrows move the magnifier, go through the windows, or move a rectangle. With Shift they change its size, and with Control all go slowly.
  _step([x, y], modifiers) {
    const step = modifiers & Clutter.ModifierType.CONTROL_MASK ? 1 : 10;
    if (this._mode === 'colour') return this._aim(this._at[0] + x, this._at[1] + y);
    if (this._mode === 'window') return this._hover(this._windows.at((this._windows.indexOf(this._window) + x + y) % this._windows.length));
    if (this._mode === 'freeform') return;
    const {x: left, y: top, width, height} = this._monitor;
    const rect = this._rect ?? {x: left + Math.round(width / 4), y: top + Math.round(height / 4), width: Math.round(width / 2), height: Math.round(height / 2)};
    if (this._rect && modifiers & Clutter.ModifierType.SHIFT_MASK) {
      rect.width = Math.min(Math.max(rect.width + x * step, 8), left + width - rect.x);
      rect.height = Math.min(Math.max(rect.height + y * step, 8), top + height - rect.y);
    } else if (this._rect) {
      rect.x = Math.min(Math.max(rect.x + x * step, left), left + width - rect.width);
      rect.y = Math.min(Math.max(rect.y + y * step, top), top + height - rect.height);
    }
    this._mark({...rect});
  }
}
