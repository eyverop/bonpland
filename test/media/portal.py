"""The Settings part of the desktop portal, and nothing else: the real one hangs without a login.

GTK on Wayland takes the font and the side of the window buttons only from here; without it, it keeps its own defaults.
"""
import sys
from gi.repository import Gio, GLib

NAMES = ['org.gnome.desktop.' + name for name in ('interface', 'wm.preferences', 'sound', 'privacy', 'a11y', 'a11y.interface', 'input-sources')]
INTERFACE, PATH, LOOK = 'org.freedesktop.portal.Settings', '/org/freedesktop/portal/desktop', 'org.freedesktop.appearance'
XML = f'''<node><interface name="{INTERFACE}">
<method name="ReadAll"><arg type="as" direction="in"/><arg type="a{{sa{{sv}}}}" direction="out"/></method>
<method name="Read"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
<method name="ReadOne"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
<signal name="SettingChanged"><arg type="s"/><arg type="s"/><arg type="v"/></signal>
<property name="version" type="u" access="read"/></interface></node>'''
source = Gio.SettingsSchemaSource.get_default()
SETTINGS = {name: Gio.Settings.new(name) for name in NAMES if source.lookup(name, True)}


def look():
    dark = SETTINGS['org.gnome.desktop.interface'].get_string('color-scheme') == 'prefer-dark'
    return {'color-scheme': GLib.Variant('u', int(dark)), 'contrast': GLib.Variant('u', 0)}


def everything():
    return {LOOK: look()} | {name: {key: s.get_value(key) for key in s.props.settings_schema.list_keys()} for name, s in SETTINGS.items()}


def answer(bus, sender, path, interface, method, args, call):
    if method == 'ReadAll':
        return call.return_value(GLib.Variant('(a{sa{sv}})', (everything(),)))
    value = everything().get(args[0], {}).get(args[1])
    if value is None:
        return call.return_dbus_error('org.freedesktop.portal.Error.NotFound', 'Requested setting not found')
    call.return_value(GLib.Variant('(v)', (GLib.Variant('v', value) if method == 'Read' else value,)))  # Read wraps it twice, as the real one


def changed(settings, key, name):
    say = lambda *what: BUS.emit_signal(None, PATH, INTERFACE, 'SettingChanged', GLib.Variant('(ssv)', what))
    say(name, key, settings.get_value(key))
    if key == 'color-scheme':
        say(LOOK, key, look()[key])


BUS = Gio.bus_get_sync(Gio.BusType.SESSION)
BUS.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], answer, lambda *_: GLib.Variant('u', 2), None)
for name, settings in SETTINGS.items():
    settings.connect('changed', changed, name)
loop = GLib.MainLoop()
Gio.bus_own_name_on_connection(BUS, 'org.freedesktop.portal.Desktop', Gio.BusNameOwnerFlags.NONE, None, lambda *_: sys.exit('the name of the portal is taken'))
loop.run()
