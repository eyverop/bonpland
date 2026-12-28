// The widgets of the desktop, as in macOS: calendar, weather, clock and battery, at the top left of the main screen.
// They sit under the windows and over the desktop icons. They keep their colours while the desktop has the keyboard,
// and turn into glass of the wallpaper while a window has it. Nothing here runs by the second.
import Cairo from 'cairo';
import Clutter from 'gi://Clutter';
import GdkPixbuf from 'gi://GdkPixbuf';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GnomeDesktop from 'gi://GnomeDesktop';
import GWeather from 'gi://GWeather';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

// The measures of macOS, in the pixels of GNOME.
const SIZE = 164;
const GAP = 16;
const LEFT = 16;
const TOP = 13;
const RADIUS = 26;

const WORDS = {
  en: ['Desktop Widgets', 'Remove Widget'],
  es: ['Widgets del escritorio', 'Quitar widget'],
  zh: ['桌面小组件', '移除小组件'],
};
const DAYS = ['sunday S', 'monday M', 'tuesday T', 'wednesday W', 'thursday T', 'friday F', 'saturday S'];

export const isDesktop = window => window.window_type === Meta.WindowType.DESKTOP ||
  /^com\.(desktop|rastersoft)\.ding$/.test(window.get_gtk_application_id() ?? '');

function box(orientation, params = {}) {
  return new St.Widget({layout_manager: new Clutter.BoxLayout({orientation}), ...params});
}
const column = params => box(Clutter.Orientation.VERTICAL, params);
const row = params => box(Clutter.Orientation.HORIZONTAL, params);

function label(text, name, x = Clutter.ActorAlign.START) {
  return new St.Label({text, style_class: name, x_align: x, y_align: Clutter.ActorAlign.CENTER, x_expand: true});
}

function cell(text, kind = '') {
  const centre = {x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER};
  return new St.Bin({
    style_class: 'bonpland-widget-cell',
    child: new St.Bin({style_class: `bonpland-widget-day ${kind}`, ...centre, child: new St.Label({text, ...centre})}),
  });
}

function rounded(cr, width, height, radius, inset = 0) {
  const r = radius - inset, a = radius, b = width - radius, c = height - radius;
  cr.newPath();
  cr.arc(b, a, r, -Math.PI / 2, 0);
  cr.arc(b, c, r, 0, Math.PI / 2);
  cr.arc(a, c, r, Math.PI / 2, Math.PI);
  cr.arc(a, a, r, Math.PI, 1.5 * Math.PI);
  cr.closePath();
}

// A drawing of SIZE x SIZE, whatever the scale of the screen.
function drawing(draw) {
  const area = new St.DrawingArea({style_class: 'bonpland-widget-drawing', x_expand: true, y_expand: true});
  area.connect('repaint', () => {
    const cr = area.get_context(), [width] = area.get_surface_size();
    if (width > 0) {
      cr.scale(width / SIZE, width / SIZE);
      draw(cr);
    }
    cr.$dispose();
  });
  return area;
}

let clock; // only one, and never let go: it has settings inside that nobody else can release. See disable() in extension.js.

export class Widgets {
  constructor(settings, icons) {
    this._settings = settings;
    this._icons = icons;
  }

  enable() {
    this._language = WORDS[GLib.get_language_names()[0].slice(0, 2)] ?? WORDS.en;
    this._file = GLib.build_filenamev([GLib.get_user_data_dir(), 'bonpland', 'widgets.json']);
    this._removed = new Set();
    try {
      this._removed = new Set(JSON.parse(new TextDecoder().decode(GLib.file_get_contents(this._file)[1])));
    } catch {
      // Nothing was ever removed.
    }
    this._cards = [];
    this._cancellable = new Gio.Cancellable();
    this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
    this._background = new Gio.Settings({schema_id: 'org.gnome.desktop.background'});
    const icons = Gio.SettingsSchemaSource.get_default().lookup('org.gnome.shell.extensions.ding', true);
    this._desktop = icons && new Gio.Settings({settings_schema: icons});

    // A switch under the calendar, where macOS has "Edit Widgets": off removes them all, on brings back every one.
    this._switch = new PopupMenu.PopupSwitchMenuItem(this._language[0], !this._removed.has('all'));
    this._switch.connect('toggled', (_, on) => {
      this._removed = new Set(on ? [] : ['all']);
      this._save();
    });
    Main.panel.statusArea.dateMenu?.menu.addMenuItem(this._switch);

    // It follows the time, the time zone and waking up. It speaks once a minute.
    this._clock = clock ??= new GnomeDesktop.WallClock();
    this._clock.connectObject('notify::clock', () => this._tick(), this);
    this._interface.connectObject('changed::color-scheme', () => this._render(), this);
    this._background.connectObject('changed', () => this._render(true), this);
    this._settings.connectObject('changed', () => this._render(), this);
    global.display.connectObject(
      'restacked', () => this._stack(),
      'workareas-changed', () => this._render(true),
      'notify::focus-window', () => this._style(), this);
    Main.layoutManager.connectObject('monitors-changed', () => this._render(true), this);
    St.ThemeContext.get_for_stage(global.stage).connectObject('notify::scale-factor', () => this._render(true), this);

    // The weather of GNOME, with the city that the user chose in GNOME Weather. Without one there is no widget.
    this._weather = Main.panel.statusArea.dateMenu?._weatherItem?._weatherClient;
    this._weather?.connectObject('changed', () => this._render(), this);
    if (this._weather?.hasLocation)
      this._weather.update();

    Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, null, 'org.freedesktop.UPower',
      '/org/freedesktop/UPower/devices/DisplayDevice', 'org.freedesktop.UPower.Device', this._cancellable, (_, result) => {
        try {
          const proxy = Gio.DBusProxy.new_for_bus_finish(result);
          if (!this._container)
            return;
          this._power = proxy;
          proxy.connectObject('g-properties-changed', () => this._hasBattery() === this._cards.some(c => c.name === 'battery') ? this._redraw() : this._render(), this);
          this._render();
        } catch (error) {
          if (!error.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
            console.warn(`bonpland: no battery: ${error.message}`);
        }
      });

    // It may start after us.
    Main.extensionManager.connectObject('extension-state-changed', (_, extension) => extension.uuid === 'blur-my-shell@aunetx' && this._render(), this);
    this._render(true);
  }

  disable() {
    this._cancellable.cancel();
    this._clock.disconnectObject(this);
    this._interface.disconnectObject(this);
    this._background.disconnectObject(this);
    this._settings.disconnectObject(this);
    global.display.disconnectObject(this);
    Main.layoutManager.disconnectObject(this);
    St.ThemeContext.get_for_stage(global.stage).disconnectObject(this);
    Main.extensionManager.disconnectObject(this);
    this._weather?.disconnectObject(this);
    this._power?.disconnectObject(this);
    this._clear();
    this._switch.destroy();
    for (const settings of [this._interface, this._background, this._desktop]) settings?.run_dispose();
    this._container = this._switch = this._clock = this._interface = this._background = this._desktop = null;
    this._weather = this._power = this._cancellable = this._blurred = null;
  }

  _save() {
    GLib.mkdir_with_parents(GLib.path_get_dirname(this._file), 0o755);
    GLib.file_set_contents(this._file, JSON.stringify([...this._removed]));
    this._render();
  }

  // Over the background and over the window of the desktop icons, which would take the clicks; under every other window.
  // Where the icons start at the top left, they stay under them, so that no icon is ever covered.
  _stack() {
    // From the group itself: the desktop icons hide their window from global.get_window_actors().
    const under = global.window_group.get_children().filter(a => a === Main.layoutManager._backgroundGroup ||
      a instanceof Meta.WindowActor && a.meta_window && isDesktop(a.meta_window));
    let sibling = under.at(-1);
    if (this._desktop?.get_string('start-corner') === 'top-left')
      sibling = Main.layoutManager._backgroundGroup;
    if (sibling && this._container?.get_parent())
      global.window_group.set_child_above_sibling(this._container, sibling);
  }

  _tick() {
    const now = GLib.DateTime.new_now_local();
    if (now.format('%F') !== this._date)
      this._render();
    else
      this._redraw();
    if (now.get_minute() % 30 === 0 && this._weather?.hasLocation)
      this._weather.update();
  }

  _redraw() {
    this._cards.forEach(card => card.drawing?.queue_repaint());
  }

  _hasBattery() {
    const value = name => this._power?.get_cached_property(name)?.unpack();
    return value('Type') === 2 && value('IsPresent') === true;
  }

  _clear() {
    for (const card of this._cards) {
      card.menu?.destroy();
      card.actor.destroy();
    }
    this._cards = [];
    this._container?.destroy();
    this._container = null;
  }

  _render(wallpaper = false) {
    this._clear();
    this._date = GLib.DateTime.new_now_local().format('%F');
    this._look = this._settings.get_string('icon-style'); // the widgets go with the icons
    this._dark = this._interface.get_string('color-scheme') === 'prefer-dark' || this._look === 'dark';
    // Blur my Shell bends the wallpaper behind the square. Without it, the picture of _blur().
    this._liquid = this._settings.get_boolean('liquid-glass') && Main.extensionManager.lookup('blur-my-shell@aunetx')?.state === 1;
    this._switch.setToggleState(!this._removed.has('all'));
    const monitor = Main.layoutManager.primaryMonitor;
    if (!monitor || this._removed.has('all'))
      return;
    if (!this._liquid && (wallpaper || !this._blurred || this._blurredDark !== this._dark))
      this._blur(monitor);

    const info = this._weather?.available && this._weather.hasLocation && this._weather.info?.is_valid() ? this._weather.info : null;
    const builders = {
      calendar: () => this._calendar(),
      weather: info && (() => this._forecast(info)),
      clock: () => this._face(),
      battery: this._hasBattery() && (() => this._battery()),
    };
    const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
    const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
    this._container = new St.Widget({style_class: 'bonpland-widgets', layout_manager: new Clutter.FixedLayout()});
    this._container.set_position(area.x + LEFT * scale, area.y + TOP * scale);
    for (const [name, build] of Object.entries(builders)) {
      if (!build || this._removed.has(name))
        continue;
      const index = this._cards.length;
      const x = (index % 2) * (SIZE + GAP) * scale, y = Math.floor(index / 2) * (SIZE + GAP) * scale;
      const card = {name};
      const {content, drawn, open, day} = build();
      card.day = day;
      content.x_expand = content.y_expand = true; // the whole square, from its top
      card.drawing = drawn;
      card.actor = new St.Widget({name: `bonpland-widget-${name}`, layout_manager: new Clutter.BinLayout(), reactive: true, track_hover: false});
      card.actor.set_position(x, y);
      card.glass = this._liquid ? new St.Widget({style_class: 'bonpland-widget-pane bms-popup-blur-target'}) : drawing(cr => this._glass(cr, (area.x - monitor.x) / scale + LEFT + x / scale, (area.y - monitor.y) / scale + TOP + y / scale, monitor, scale));
      card.actor.add_child(card.glass);
      card.actor.add_child(content);
      card.actor.connect('button-press-event', (_, event) => {
        if (event.get_button() === Clutter.BUTTON_SECONDARY)
          this._menu(card).open();
        else if (event.get_button() === Clutter.BUTTON_PRIMARY)
          open?.();
        return Clutter.EVENT_STOP;
      });
      this._container.add_child(card.actor);
      this._cards.push(card);
    }
    this._style();
    global.window_group.add_child(this._container); // now that it is full: Blur my Shell looks for the glass in it when it arrives
    this._stack();
  }

  _style() {
    const focus = global.display.focus_window;
    this._isGlass = this._look === 'clear' || !!focus && !isDesktop(focus);
    const style = `bonpland-widget ${this._isGlass ? 'bonpland-widget-glass' : 'bonpland-widget-solid'} bonpland-widget-${this._dark ? 'dark' : 'light'}${this._isGlass && this._liquid ? ' bonpland-widget-liquid' : ''}`;
    for (const card of this._cards) {
      card.actor.style_class = `${style} bonpland-widget-${card.name}${card.day ? ' bonpland-widget-day-sky' : ''}`;
      card.glass.visible = this._isGlass;
      if (this._look === 'tinted' && !this._isGlass)
        this._icons.dress(card.actor);
      else
        this._icons.undress(card.actor);
      card.drawing?.queue_repaint();
    }
  }

  _menu(card) {
    if (!card.menu) {
      card.menu = new PopupMenu.PopupMenu(card.actor, 0, St.Side.TOP);
      card.menu.actor.hide();
      Main.uiGroup.add_child(card.menu.actor);
      card.manager = new PopupMenu.PopupMenuManager(card.actor);
      card.manager.addMenu(card.menu);
      card.menu.addAction(this._language[1], () => {
        this._removed.add(card.name);
        // Once the menu has closed: it goes away with its widget.
        GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
          if (this._container)
            this._save();
          return GLib.SOURCE_REMOVE;
        });
      });
    }
    return card.menu;
  }

  _app(id) {
    return Shell.AppSystem.get_default().lookup_app(id);
  }

  _calendar() {
    const now = GLib.DateTime.new_now_local(), today = now.get_day_of_month(), start = Shell.util_get_week_start();
    const first = GLib.DateTime.new_local(now.get_year(), now.get_month(), 1, 12, 0, 0);
    const blank = (first.get_day_of_week() % 7 - start + 7) % 7;
    const days = first.add_months(1).add_days(-1).get_day_of_month();
    const weeks = Math.ceil((blank + days) / 7);
    const rest = GLib.dpgettext2('gnome-shell', 'calendar-no-work', '06'); // the days off of the country
    const weekday = column => (start + column) % 7;
    const off = day => rest.includes(`${day}`) ? 'bonpland-widget-off' : '';

    const content = column({style_class: 'bonpland-widget-month'});
    content.add_child(label(now.format('%OB').toLocaleUpperCase(), 'bonpland-widget-title'));
    const header = row({style_class: 'bonpland-widget-header'});
    for (let i = 0; i < 7; i++) {
      const [day, letter] = DAYS[weekday(i)].split(' ');
      header.add_child(cell(GLib.dpgettext2('gnome-shell', `grid ${day}`, letter), off(weekday(i))));
    }
    content.add_child(header);
    for (let week = 0; week < weeks; week++) {
      const line = row({style_class: weeks > 5 ? 'bonpland-widget-week bonpland-widget-six' : 'bonpland-widget-week'});
      for (let i = 0; i < 7; i++) {
        const day = week * 7 + i - blank + 1, shown = day > 0 && day <= days;
        line.add_child(cell(shown ? `${day}` : '', day === today ? 'bonpland-widget-today' : off(weekday(i))));
      }
      content.add_child(line);
    }
    const open = () => {
      const app = this._app('org.gnome.Calendar.desktop');
      app ? app.activate() : Main.panel.statusArea.dateMenu?.menu.open();
    };
    return {content, open};
  }

  _forecast(info) {
    const location = info.get_location();
    const [known, degrees] = info.get_value_temp(GWeather.TemperatureUnit.DEFAULT);
    const conditions = info.get_conditions();
    const content = column({style_class: `bonpland-widget-sky ${info.is_daytime() ? 'bonpland-widget-daytime' : ''}`});
    content.add_child(label(location.get_city_name() ?? location.get_name(), 'bonpland-widget-city'));
    content.add_child(label(known ? `${Math.round(degrees)}°` : '–', 'bonpland-widget-degrees'));
    content.add_child(new St.Widget({y_expand: true}));
    content.add_child(new St.Icon({icon_name: info.get_symbolic_icon_name(), style_class: 'bonpland-widget-icon', x_align: Clutter.ActorAlign.START}));
    content.add_child(label(conditions && conditions !== '-' ? conditions : info.get_sky(), 'bonpland-widget-sky-text'));
    return {content, day: info.is_daytime(), open: () => this._app('org.gnome.Weather.desktop')?.activate()};
  }

  _face() {
    const drawn = drawing(cr => {
      const now = GLib.DateTime.new_now_local(), middle = SIZE / 2, face = 71;
      const glass = this._isGlass, ink = this._dark || glass && !this._liquid ? 1 : 0.11;
      cr.arc(middle, middle, face, 0, 2 * Math.PI);
      if (glass)
        cr.setSourceRGBA(1, 1, 1, this._dark ? 0.08 : 0.16);
      else
        cr.setSourceRGBA(this._dark ? 0 : 1, this._dark ? 0 : 1, this._dark ? 0 : 1, 1);
      cr.fill();
      cr.translate(middle, middle);
      cr.setLineCap(Cairo.LineCap.ROUND);
      for (let i = 0; i < 60; i++) {
        const angle = i * Math.PI / 30, sin = Math.sin(angle), cos = -Math.cos(angle);
        cr.moveTo(sin * (face - 3), cos * (face - 3));
        cr.lineTo(sin * (face - 7), cos * (face - 7));
        cr.setLineWidth(1.3);
        cr.setSourceRGBA(ink, ink, ink, i % 5 ? 0.3 : 0.85);
        cr.stroke();
      }
      cr.setSourceRGBA(ink, ink, ink, 1);
      cr.selectFontFace('SF Pro Display', Cairo.FontSlant.NORMAL, Cairo.FontWeight.BOLD);
      cr.setFontSize(15.5);
      for (let hour = 1; hour <= 12; hour++) {
        const angle = hour * Math.PI / 6, text = `${hour}`, size = cr.textExtents(text);
        cr.moveTo(Math.sin(angle) * 51 - size.width / 2 - size.xBearing, -Math.cos(angle) * 51 - size.height / 2 - size.yBearing);
        cr.showText(text);
      }
      const hand = (turns, length, width) => {
        const angle = turns * 2 * Math.PI, sin = Math.sin(angle), cos = -Math.cos(angle);
        cr.setLineWidth(2.4);
        cr.moveTo(0, 0);
        cr.lineTo(sin * 12, cos * 12);
        cr.stroke();
        cr.setLineWidth(width);
        cr.moveTo(sin * 12, cos * 12);
        cr.lineTo(sin * length, cos * length);
        cr.stroke();
      };
      hand((now.get_hour() % 12 + now.get_minute() / 60) / 12, 40, 6);
      hand(now.get_minute() / 60, 63, 5);
      cr.arc(0, 0, 4, 0, 2 * Math.PI);
      cr.setSourceRGB(1, 0.62, 0.04);
      cr.fill();
      cr.arc(0, 0, 1.8, 0, 2 * Math.PI);
      cr.setSourceRGB(ink, ink, ink);
      cr.fill();
    });
    return {content: drawn, drawn, open: () => this._app('org.gnome.clocks.desktop')?.activate()};
  }

  _battery() {
    const drawn = drawing(cr => {
      const value = name => this._power?.get_cached_property(name)?.unpack() ?? 0;
      const level = value('Percentage') / 100, state = value('State'); // 1 charging, 4 full
      const ink = this._dark || this._isGlass && !this._liquid ? 1 : 0;
      cr.setLineCap(Cairo.LineCap.ROUND);
      cr.setLineWidth(6.5);
      for (const [x, y] of [[46, 46], [118, 46], [46, 118], [118, 118]]) {
        cr.newSubPath();
        cr.arc(x, y, 29, 0, 2 * Math.PI);
        cr.setSourceRGBA(ink, ink, ink, 0.13);
        cr.stroke();
      }
      cr.newSubPath();
      cr.arc(46, 46, 29, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * level);
      if (level <= 0.2 && state !== 1)
        cr.setSourceRGB(1, 0.23, 0.19);
      else
        cr.setSourceRGB(0.11, 0.75, 0.31);
      cr.stroke();
      // A laptop, in the middle of its ring.
      cr.setSourceRGBA(ink, ink, ink, 0.9);
      cr.setLineWidth(2.2);
      cr.rectangle(35, 38, 22, 14);
      cr.stroke();
      cr.moveTo(31, 56);
      cr.lineTo(61, 56);
      cr.stroke();
      if (state === 1 || state === 4) { // the bolt of charging, over the ring
        [[49, 8], [41, 19], [46, 19], [43, 27], [51, 16], [46, 16]].forEach(([x, y], i) => i ? cr.lineTo(x, y) : cr.moveTo(x, y));
        cr.closePath();
        cr.fill();
      }
    });
    const open = () => this._app('gnome-power-panel.desktop')?.activate();
    return {content: drawn, drawn, open};
  }

  // The wallpaper, very small: stretched again over the screen it is the blur behind the glass, without any work per frame.
  _blur(monitor) {
    this._blurred = null;
    this._blurredDark = this._dark;
    try {
      const uri = this._background.get_string(this._dark ? 'picture-uri-dark' : 'picture-uri');
      let path = Gio.File.new_for_uri(uri).get_path();
      if (path.endsWith('.xml')) // a wallpaper that changes with the hour: its first picture
        path = new TextDecoder().decode(GLib.file_get_contents(path)[1]).match(/<(?:file|from)>\s*([^<]+?)\s*</)[1];
      const picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 192, -1, true);
      const width = 48, height = Math.max(1, Math.round(width * picture.height / picture.width));
      const small = picture.scale_simple(width, height, GdkPixbuf.InterpType.BILINEAR)
        .scale_simple(width * 8, height * 8, GdkPixbuf.InterpType.BILINEAR);
      const file = GLib.build_filenamev([GLib.get_user_runtime_dir(), 'bonpland-widgets.png']);
      small.savev(file, 'png', [], []);
      const surface = Cairo.ImageSurface.createFromPNG(file);
      this._blurred = {surface, width: small.width, height: small.height, monitor: monitor.index};
    } catch (error) {
      console.warn(`bonpland: the glass is flat, the wallpaper cannot be read: ${error.message}`);
    }
  }

  _glass(cr, x, y, monitor, scale) {
    rounded(cr, SIZE, SIZE, RADIUS);
    cr.save();
    cr.clip();
    if (this._blurred) { // covering the screen and centred, as GNOME draws it
      const {surface, width, height} = this._blurred;
      const screenWidth = monitor.width / scale, screenHeight = monitor.height / scale;
      const zoom = Math.max(screenWidth / width, screenHeight / height);
      cr.translate((screenWidth - width * zoom) / 2 - x, (screenHeight - height * zoom) / 2 - y);
      cr.scale(zoom, zoom);
      cr.setSourceSurface(surface, 0, 0);
      cr.paint();
    }
    cr.restore();
    rounded(cr, SIZE, SIZE, RADIUS);
    if (this._dark)
      cr.setSourceRGBA(0, 0, 0, 0.55);
    else
      cr.setSourceRGBA(0.12, 0.08, 0.05, 0.16);
    cr.fill();
    // The edge of the glass catches the light above and below.
    const edge = new Cairo.LinearGradient(0, 0, SIZE * 0.35, SIZE);
    edge.addColorStopRGBA(0, 1, 1, 1, this._dark ? 0.24 : 0.45);
    edge.addColorStopRGBA(0.3, 1, 1, 1, 0.06);
    edge.addColorStopRGBA(0.75, 1, 1, 1, 0.05);
    edge.addColorStopRGBA(1, 1, 1, 1, this._dark ? 0.18 : 0.32);
    rounded(cr, SIZE, SIZE, RADIUS, 0.6);
    cr.setSource(edge);
    cr.setLineWidth(1.2);
    cr.stroke();
  }
}
