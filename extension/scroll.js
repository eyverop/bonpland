// Automatic scrolling with the wheel button. The service (scroll/bonpland-scroll) reads the mouse, which an extension
// cannot do over the windows. This decides by the window under the pointer, and shows where the scrolling started.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {isDesktop} from './widgets.js';

const SOCKET = '/run/bonpland-scroll/socket';
const SIZE = 40;
const RETRY = 5; // seconds
const LEAVING = 500000; // microseconds

function scrollsByItself(window) { // the browsers: there, on a link, the click opens a tab
  if (/firefox|librewolf|floorp/i.test(window.get_wm_class() ?? ''))
    return true;
  try { // Chromium and its family only do it when they were opened with this
    const [, line] = GLib.file_get_contents(`/proc/${window.get_pid()}/cmdline`);
    return new TextDecoder().decode(line).includes('MiddleClickAutoscroll');
  } catch {
    return false;
  }
}

function windowAt(x, y) { // null over the bar, the dock, a menu or the wallpaper
  let actor = global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y);
  while (actor && !(actor instanceof Meta.WindowActor))
    actor = actor.get_parent();
  return actor?.meta_window ?? null;
}

export class Scroll {
  constructor(extension) {
    this._icon = Gio.icon_new_for_string(`${extension.path}/scroll.svg`);
  }

  enable() {
    this._mouse = new Gio.Settings({schema_id: 'org.gnome.desktop.peripherals.mouse'});
    this._cancellable = new Gio.Cancellable();
    this._left = -LEAVING;
    this._overview = Main.overview.connect('hidden', () => (this._left = GLib.get_monotonic_time()));
    this._connect(this._cancellable);
  }

  disable() {
    this._stop();
    Main.overview.disconnect(this._overview);
    this._cancellable.cancel();
    if (this._retry)
      GLib.source_remove(this._retry);
    this._connection?.close(null); // the service lets go of the mouse
    this._mouse.run_dispose();
    this._retry = this._connection = this._cancellable = this._mouse = null;
  }

  async _connect(cancellable) {
    try {
      this._connection = await new Promise((resolve, reject) => {
        new Gio.SocketClient().connect_async(new Gio.UnixSocketAddress({path: SOCKET}), cancellable, (client, result) => {
          try {
            resolve(client.connect_finish(result));
          } catch (error) {
            reject(error);
          }
        });
      });
      const input = new Gio.DataInputStream({base_stream: this._connection.get_input_stream()});
      for (let word; (word = await this._read(input, cancellable)) !== null;) {
        if (word === 'click')
          this._start();
        else if (word === 'stop')
          this._hide();
      }
    } catch (error) {
      if (!(error instanceof GLib.Error)) // otherwise the service is not there, or restarts
        console.error(error);
    }
    if (cancellable.is_cancelled())
      return;
    this._hide();
    this._connection?.close(null);
    this._connection = null;
    this._retry = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, RETRY, () => {
      this._retry = null;
      this._connect(cancellable);
      return GLib.SOURCE_REMOVE;
    });
  }

  _read(input, cancellable) {
    return new Promise((resolve, reject) => {
      input.read_line_async(GLib.PRIORITY_DEFAULT, cancellable, (_, result) => {
        try {
          resolve(input.read_line_finish_utf8(result)[0]);
        } catch (error) {
          reject(error);
        }
      });
    });
  }

  _send(text) {
    try {
      this._connection?.get_output_stream().write_all(`${text}\n`, null);
    } catch {
      // The reader notices that the service is gone.
    }
  }

  _start() {
    // In the overview the wheel button opens a window. Without animations it has already closed when the click arrives here.
    if (GLib.get_monotonic_time() - this._left < LEAVING)
      return;
    const [x, y] = global.get_pointer();
    const window = Main.actionMode === Shell.ActionMode.NORMAL && !this._indicator ? windowAt(x, y) : null;
    // In full screen there are games, remote desktops and videos, which want the wheel button for themselves.
    if (!window || isDesktop(window) || window.is_fullscreen() || scrollsByItself(window))
      return;

    // The speed of the pointer that the user chose; negative, so that down stays down, with natural scrolling.
    const speed = Math.max(0.2, 1 + this._mouse.get_double('speed'));
    this._send(`start ${this._mouse.get_boolean('natural-scroll') ? -speed : speed}`);

    const size = SIZE * St.ThemeContext.get_for_stage(global.stage).scale_factor;
    this._indicator = new St.Icon({gicon: this._icon, icon_size: SIZE, style_class: 'bonpland-scroll', x: Math.round(x - size / 2), y: Math.round(y - size / 2)});
    Main.uiGroup.add_child(this._indicator);
    this._showPointer(false);
    // Escape, and whatever takes the keyboard to another place.
    this._escape = global.display.grab_accelerator('Escape', Meta.KeyBindingFlags.NONE);
    if (this._escape)
      Main.wm.allowKeybinding(Meta.external_binding_name_for_action(this._escape), Shell.ActionMode.ALL);
    global.display.connectObject(
      'accelerator-activated', (_, action) => action === this._escape && this._stop(),
      // The click itself can still be on its way to give the keyboard to this window.
      'notify::focus-window', () => global.display.focus_window !== window && this._stop(), this);
    Main.overview.connectObject('showing', () => this._stop(), this);
  }

  _stop() {
    if (this._indicator)
      this._send('stop');
    this._hide();
  }

  _hide() {
    if (!this._indicator)
      return;
    global.display.disconnectObject(this);
    Main.overview.disconnectObject(this);
    if (this._escape)
      global.display.ungrab_accelerator(this._escape);
    this._indicator.destroy();
    this._indicator = null;
    this._showPointer(true);
  }

  _showPointer(visible) { // under the indicator, as in Windows
    const tracker = global.backend.get_cursor_tracker?.() ?? Meta.CursorTracker.get_for_display(global.display);
    const seat = (Clutter.get_default_backend?.() ?? global.stage.get_context().get_backend()).get_default_seat(); // the second one, since GNOME 51
    if (!visible)
      seat.inhibit_unfocus(); // without a pointer, the window under it would not get the wheel
    if (tracker.inhibit_cursor_visibility) { // GNOME 49
      visible ? tracker.uninhibit_cursor_visibility() : tracker.inhibit_cursor_visibility();
    } else {
      tracker.disconnectObject(this);
      tracker.set_pointer_visible(visible);
      if (!visible) // the wheel itself brings it back
        tracker.connectObject('visibility-changed', () => tracker.get_pointer_visible() && tracker.set_pointer_visible(false), this);
    }
    if (visible)
      seat.uninhibit_unfocus();
  }
}
