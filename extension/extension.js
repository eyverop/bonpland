import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import * as Background from 'resource:///org/gnome/shell/ui/background.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {WorkspaceBackground} from 'resource:///org/gnome/shell/ui/workspace.js';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import {Snip} from './snip.js';
import {Scroll} from './scroll.js';
import {Keys} from './keys.js';
import {Style} from './style.js';
import {Liquid} from './liquid.js';
import {Icons} from './icons.js';
import {Widgets} from './widgets.js';
import {Control} from './control.js';

export default class Bonpland extends Extension {
  enable() {
    // Mission Control: the windows spread over the wallpaper, instead of over a smaller copy of it.
    this._injections = new InjectionManager();
    this._injections.overrideMethod(WorkspaceBackground.prototype, '_updateBorderRadius', original => function () {
      original.call(this);
      this._bin.opacity = 0;
      this.style = 'box-shadow: none; background-color: transparent;';
    });
    this._build();
    this._changed = Main.layoutManager.connect('monitors-changed', () => { this._clear(); this._build(); });
    const settings = this._settings = this.getSettings('org.gnome.shell.extensions.bonpland'), icons = new Icons(settings);
    this._parts = [new Snip(this, settings), new Scroll(this), new Keys(), new Style(), new Liquid(settings), icons, new Widgets(settings, icons), new Control()];
    this._parts.forEach(part => part.enable());
  }

  disable() {
    this._parts.forEach(part => part.disable());
    this._parts = null;
    // Here and in every part: settings left to the garbage collector freeze GNOME Shell if any setting changes at that moment.
    // https://gitlab.gnome.org/GNOME/gjs/-/work_items/696
    this._settings.run_dispose();
    this._settings = null;
    Main.layoutManager.disconnect(this._changed);
    this._injections.clear();
    this._injections = null;
    this._clear();
    this._placeOsd(Clutter.ActorAlign.CENTER, Clutter.ActorAlign.END);
  }

  _build() {
    this._wallpaper = new Meta.BackgroundGroup();
    Main.layoutManager.overviewGroup.insert_child_at_index(this._wallpaper, 0);
    this._managers = Main.layoutManager.monitors.map((_, monitorIndex) => new Background.BackgroundManager({container: this._wallpaper, monitorIndex}));
    this._placeOsd(Clutter.ActorAlign.END, Clutter.ActorAlign.START);
  }

  _clear() {
    this._managers.forEach(manager => manager.destroy());
    this._wallpaper.destroy();
    this._managers = this._wallpaper = null;
  }

  _placeOsd(x, y) { // volume and brightness
    for (const osd of Main.osdWindowManager._osdWindows) {
      osd.x_align = x;
      osd.y_align = y;
    }
  }
}
