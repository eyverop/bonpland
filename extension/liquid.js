// Liquid Glass. Blur my Shell paints it, since GNOME 46: it takes what is behind each surface, blurs it, bends it at the edge and
// lights the rim. This gives it our two looks, follows our switches, and tells it about the surfaces that it does not know.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const BLUR = 'blur-my-shell@aunetx';
const TARGET = 'bms-popup-blur-target'; // the class with which it accepts the surfaces of others

const number = value => GLib.Variant.new_double(value);
const effect = (type, params) => new GLib.Variant('a{sv}', {
  type: GLib.Variant.new_string(type),
  id: GLib.Variant.new_string(`effect_bonpland_${type}`),
  params: new GLib.Variant('a{sv}', params),
});

function glass(dark, tinted, blur) {
  const shade = dark ? 0.17 : 0.98;
  return {
    name: GLib.Variant.new_string(`bonpland (${dark ? 'dark' : 'light'})`),
    effects: new GLib.Variant('av', [
      effect('luminosity', {saturation_multiplicator: number(tinted ? 1.2 : 1.08)}),
      effect('refraction', {
        blur_radius: number(blur * 0.48),
        strength: number(1),
        edge_size: number(26),
        reach: number(10),
        rgb_fringing: number(0.1),
        gloss: number(dark ? 0.75 : 1),
        fresnel_angle: number(-30), // the light of macOS comes from the top left
        fresnel_width: number(1),
        specular_strength: number(0.25),
        edge_shadow: number(dark ? 0.35 : 0.2),
        shadow: number(dark ? 0.2 : 0.08),
        tint: number(tinted ? 0.76 : dark ? 0.44 : 0.46),
        tint_color: new GLib.Variant('(dddd)', [shade, shade, shade + 0.01, 1]),
      }),
    ]),
  };
}

// Behind the translucent surfaces in gtk/glass.css. Without glass, a plain sheet of that colour.
function windowGlass(dark, tinted, blur, on) {
  return {
    name: GLib.Variant.new_string('bonpland (windows)'),
    effects: new GLib.Variant('av', [
      ...(on ? [effect('dual_kawase_blur', {unscaled_radius: number(blur * 2), brightness: number(dark ? 0.6 : 1)})] : []),
      effect('color', {
        color: new GLib.Variant('(dddd)', [...(dark ? [0.165, 0.161, 0.157] : [0.929, 0.929, 0.925]), !on ? 1 : tinted ? 0.5 : 0.1]),
        blend_mode: GLib.Variant.new_int32(0),
      }),
    ]),
  };
}

export class Liquid {
  constructor(settings) {
    this._settings = settings;
  }

  enable() {
    const folder = Main.extensionManager.lookup(BLUR)?.dir.get_child('schemas').get_path();
    try {
      const source = Gio.SettingsSchemaSource.new_from_directory(folder, Gio.SettingsSchemaSource.get_default(), false);
      const open = name => new Gio.Settings({settings_schema: source.lookup(`org.gnome.shell.extensions.blur-my-shell${name}`, false)});
      this._all = open('');
      this._parts = [open('.popup'), open('.dash-to-dock')];
      this._bar = open('.panel');
      this._windows = open('.applications');
      if (!this._parts.every(part => part.settings_schema.has_key('pipeline-light'))) throw new Error('it is too old');
    } catch (error) {
      console.log(`bonpland: no Liquid Glass without Blur my Shell: ${error.message}`);
      return;
    }
    this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
    this._interface.connectObject('changed::color-scheme', () => { this._paint(); this._plain(); }, this);
    this._settings.connectObject('changed::glass-style', () => this._paint(), 'changed::glass-blur', () => this._soon(),
      'changed::liquid-glass', () => this._switch(), this);
    this._paint();
    for (const part of this._parts) {
      for (const style of ['light', 'dark']) { // only in place of what it comes with, never of what the user chose there
        if (/^pipeline_(default|dock)(_light)?$/.test(part.get_string(`pipeline-${style}`))) part.set_string(`pipeline-${style}`, `bonpland_${style}`);
      }
    }
    if (/^pipeline_(default|migrated_dynamic_blur)/.test(this._windows.get_string('pipeline'))) {
      this._windows.set_string('pipeline', 'bonpland_window');
      this._windows.set_boolean('pipeline-auto-mode', false);
    }
    this._seen = new Set();
    global.window_manager.connectObject('map', (_, actor) => this._list(actor.meta_window), this);
    global.get_window_actors().forEach(actor => this._list(actor.meta_window));
    if (this._settings.get_boolean('liquid-glass')) this._plain();
    else this._switch();
    Main.uiGroup.connectObject('child-added', (_, actor) => this._offer(actor), this);
    Main.uiGroup.get_children().forEach(actor => this._offer(actor));
  }

  disable() {
    if (this._timer) GLib.source_remove(this._timer);
    if (this._late) GLib.source_remove(this._late);
    this._settings.disconnectObject(this);
    this._interface?.disconnectObject(this);
    this._plain(true);
    Main.uiGroup.disconnectObject(this);
    global.window_manager.disconnectObject(this);
    for (const actor of Main.uiGroup.get_children()) this._surface(actor)?.remove_style_class_name(TARGET);
    for (const settings of [this._all, ...this._parts ?? [], this._bar, this._windows, this._interface]) settings?.run_dispose();
    this._timer = this._late = this._all = this._bar = this._windows = this._seen = this._parts = this._interface = this._classes = null;
  }

  // Every GTK 4 application takes our style, so Blur my Shell has to know them all. Chrome only borrows GTK, and paints itself.
  _list(window) {
    const name = window.get_wm_class();
    if (!name || this._seen.has(name)) return;
    this._seen.add(name);
    const listed = this._windows.get_strv('whitelist');
    if (listed.includes(name)) return;
    try {
      const maps = new TextDecoder().decode(GLib.file_get_contents(`/proc/${window.get_pid()}/maps`)[1]);
      if (maps.includes('libgtk-4.so') && !maps.includes('org.chromium.')) this._windows.set_strv('whitelist', [...listed, name]);
    } catch {} // of another user, or already closed
  }

  // The dock of Dash2Dock and the search of Search Light, which are not in the lists of Blur my Shell.
  _surface(actor) {
    if (actor._background instanceof St.Widget && actor.renderArea) return actor._background;
    return actor.name === 'searchLight' ? actor : null;
  }

  _offer(actor) {
    const surface = this._surface(actor);
    if (!surface || surface.has_style_class_name(TARGET)) return;
    surface.add_style_class_name(TARGET);
    // It only looks at what is new. If this one was there before us, starting it again is what makes it look.
    this._late ??= GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1200, () => {
      this._late = null;
      const missed = Main.uiGroup.get_children().map(other => this._surface(other)).some(other => other?.mapped && !other.has_style_class_name('bms-popup-blurred'));
      if (missed && this._settings.get_boolean('liquid-glass')) [false, true].forEach(on => this._parts[0].set_boolean('blur', on));
      return GLib.SOURCE_REMOVE;
    });
  }

  _switch() {
    const on = this._settings.get_boolean('liquid-glass');
    this._paint();
    if (on) this._plain(); // first: it puts the same classes again
    [...this._parts, this._bar].forEach(part => part.set_boolean('blur', on)); // off, none of its effects is left
    if (!on) this._plain();
  }

  // Without glass, the menus are a plain sheet, light or dark.
  _plain(stop = false) {
    this._classes?.forEach(name => Main.uiGroup.remove_style_class_name(name));
    this._classes = stop || !this._parts || this._settings.get_boolean('liquid-glass') ? []
      : ['bonpland-plain', `bms-popup-background-${this._interface.get_string('color-scheme') === 'prefer-dark' ? 'dark' : 'light'}`];
    this._classes.forEach(name => Main.uiGroup.add_style_class_name(name));
  }

  _soon() { // while the slider moves
    this._timer ??= GLib.timeout_add(GLib.PRIORITY_DEFAULT, 60, () => {
      this._timer = null;
      this._paint();
      return GLib.SOURCE_REMOVE;
    });
  }

  _paint() {
    const tinted = this._settings.get_string('glass-style') === 'tinted', blur = this._settings.get_int('glass-blur');
    const pipelines = this._all.get_value('pipelines').deepUnpack();
    pipelines.bonpland_light = glass(false, tinted, blur);
    pipelines.bonpland_dark = glass(true, tinted, blur);
    pipelines.bonpland_window = windowGlass(this._interface.get_string('color-scheme') === 'prefer-dark', tinted, blur, this._settings.get_boolean('liquid-glass'));
    const value = new GLib.Variant('a{sa{sv}}', pipelines);
    if (!value.equal(this._all.get_value('pipelines'))) this._all.set_value('pipelines', value);
  }
}
