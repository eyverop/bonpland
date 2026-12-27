// A shortcut that lives outside GSettings: from the moment it is made until destroy().
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export class Shortcut {
  constructor(keys, action) {
    this._id = global.display.grab_accelerator(keys, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT);
    if (this._id === Meta.KeyBindingAction.NONE) {
      console.warn(`bonpland: ${keys} belongs to something else`);
      return;
    }
    this._name = Meta.external_binding_name_for_action(this._id);
    Main.wm.allowKeybinding(this._name, Shell.ActionMode.ALL);
    this._pressed = global.display.connect('accelerator-activated', (_, id) => id === this._id && action());
  }

  destroy() {
    if (!this._pressed) return;
    global.display.disconnect(this._pressed);
    global.display.ungrab_accelerator(this._id);
    Main.wm.allowKeybinding(this._name, Shell.ActionMode.NONE);
  }
}
