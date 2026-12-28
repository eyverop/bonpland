import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {MonitorConstraint} from 'resource:///org/gnome/shell/ui/layout.js';
import {UserWidget} from 'resource:///org/gnome/shell/ui/userWidget.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Only loaded in unlock-dialog mode. The desktop extension stays off while
// locked. Shell still owns the prompt, input, gestures and notifications.
export default class LockStyle extends Extension {
  enable() {
    const dialog = Main.screenShield?._dialog;
    const clock = dialog?._clock;
    if (!clock?._date || !clock._time || !dialog._user || !dialog._stack ||
        !dialog._backgroundGroup || St.Settings.get().high_contrast)
      return;

    const stack = dialog._stack;
    const monitor = stack.get_parent();
    const layer = new St.Widget({
      layout_manager: new Clutter.BinLayout(),
      style_class: 'bonpland-lock-background',
    });
    layer.add_constraint(new MonitorConstraint({primary: true}));
    const heading = new St.Widget({
      layout_manager: new Clutter.BoxLayout({orientation: Clutter.Orientation.VERTICAL}),
      x_expand: true, // without them the layout ignores the alignment and centers it
      y_expand: true,
      x_align: Clutter.ActorAlign.CENTER,
      y_align: Clutter.ActorAlign.START,
      style_class: 'bonpland-lock-heading',
    });
    layer.add_child(heading);
    // Follow the original localized labels, even when GNOME fades out the clock.
    for (const [original, name] of [[clock._date, 'date'], [clock._time, 'time']]) {
      const label = new St.Label({
        x_align: Clutter.ActorAlign.CENTER,
        style_class: 'bonpland-lock-' + name,
      });
      original.bind_property('text', label, 'text', GObject.BindingFlags.SYNC_CREATE);
      heading.add_child(label);
    }

    const profile = new UserWidget(dialog._user, Clutter.Orientation.VERTICAL);
    const laters = global.compositor.get_laters();
    let later = 0;
    layer.connect('destroy', () => {
      if (later)
        laters.remove(later);
    });
    this._parts = {dialog, layer, profile};
    dialog.connectObject('destroy', () => { this._parts = null; }, layer);
    dialog.insert_child_above(layer, dialog._backgroundGroup);
    dialog.add_style_class_name('bonpland-lock');
    clock.insert_child_at_index(profile, 0);

    const position = () => {
      // Reading the box makes Shell measure now. Without it, the sizes are not of the screen but of what they would like to be.
      const box = stack.get_allocation_box();
      later = 0;
      // Keep the usual layout if large text, a small monitor or notifications
      // leave too little space. Never clip or replace a password entry.
      const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
      const free = monitor.height - (dialog._notificationsBox?.height ?? 0);
      const y = free - box.get_height() - 52 * scale;
      // Each layout has its own height: the margin keeps them from taking turns.
      const margin = layer.visible ? 40 : 200;
      const fits = y > heading.height + margin * scale && monitor.width > heading.width;
      layer.visible = fits;
      profile.visible = fits;
      clock._time.visible = clock._date.visible = !fits;
      stack.translation_y = fits ? Math.max(0, y - box.y1) : 0;
      return GLib.SOURCE_REMOVE;
    };
    // Not while Shell is still allocating: the sizes are half done, and what is shown then does not get a place.
    const queue = () => { later ||= laters.add(Meta.LaterType.BEFORE_REDRAW, position); };
    for (const actor of [stack, monitor, heading, dialog._notificationsBox])
      actor?.connectObject('notify::allocation', queue, layer);

    // Remove only the blur on the actual wallpaper. The translucent layer
    // keeps the text legible on the light wallpaper, also on software rendering.
    for (const child of dialog._backgroundGroup.get_children())
      child.get_effect('blur')?.set_enabled(false);
    queue();
  }

  disable() {
    if (!this._parts) return;
    const {dialog, layer, profile} = this._parts;
    this._parts = null;
    layer.destroy();
    profile.destroy();
    dialog.remove_style_class_name('bonpland-lock');
    dialog._clock._time.show();
    dialog._clock._date.show();
    dialog._stack.translation_y = 0;
    for (const child of dialog._backgroundGroup.get_children())
      child.get_effect('blur')?.set_enabled(true);
  }
}
