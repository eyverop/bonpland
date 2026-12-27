"""Part of bonpland, for python3-nautilus: over the files, a click of the wheel scrolls instead of opening the one under it.
On the tabs and the sidebar it does what it always did."""
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import GLib, Gtk


def pressed(click, _presses, x, y):
    widget = click.get_widget().pick(x, y, Gtk.PickFlags.DEFAULT)
    if widget and widget.get_ancestor(Gtk.ListBase):
        click.set_state(Gtk.EventSequenceState.CLAIMED)


def opened(windows, at, _removed, added):
    for n in range(at, at + added):
        click = Gtk.GestureClick(button=2, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        click.connect('pressed', pressed)
        windows.get_item(n).add_controller(click)


def start():
    global windows
    windows = Gtk.Window.get_toplevels()
    windows.connect('items-changed', opened)
    opened(windows, 0, 0, windows.get_n_items())


GLib.idle_add(start) # Files loads this before it is ready itself
