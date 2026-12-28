"""freeze.py: GNOME Shell must not freeze when a setting changes while GJS collects a Gio.Settings that was left to it.
Each thread then waits for the lock of the other: https://gitlab.gnome.org/GNOME/gjs/-/work_items/696. A process writes a
setting all the time, and here the garbage is collected after what the extension does when windows move or it is turned off."""
import subprocess, sys, time
from gi.repository import Gio, GLib

bus = Gio.bus_get_sync(Gio.BusType.SESSION)
WRITER = """ # with a pause, so that GNOME Shell has time to read them
import time
from gi.repository import Gio
look, value = Gio.Settings.new('org.gnome.desktop.interface'), 100
while True:
    value = value % 2000 + 100; look.set_int('cursor-blink-time', value); Gio.Settings.sync(); time.sleep(0.004)
"""


def ev(code):
    ok, value = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval', GLib.Variant('(s)', (code,)), None, Gio.DBusCallFlags.NONE, 20000, None).unpack()
    if not ok: raise RuntimeError(f'{value}: {code[:200]}')
    return value


for _ in range(120):
    try:
        if ev('!Main.layoutManager._startingUp && !!Main.extensionManager.lookup("bonpland@eyverop")?.stateObj?._parts') == 'true': break
    except (GLib.Error, RuntimeError): pass
    time.sleep(0.5)
else: sys.exit('FAIL GNOME Shell does not start')
time.sleep(3)
print('     the desktop icons are', ev("imports.gi.Gio.SettingsSchemaSource.get_default().lookup('org.gnome.shell.extensions.ding', true) ? 'installed' : 'missing'"), flush=True)
ev("global.ours = Main.extensionManager.lookup('bonpland@eyverop').stateObj; 1")
steps = {
    'nothing of ours': '1',
    'windows change their order': "const w = global.ours._parts.find(p => p._stack); for (let i = 0; i < 20; i++) w._stack()",
    'the extension is turned off and on, as the lock screen does': 'global.ours.disable(); global.ours.enable()',
}
writer = subprocess.Popen([sys.executable, '-c', WRITER])
try:
    for name, code in steps.items():
        start, times = time.time(), 0
        while time.time() < start + 20:
            try: ev(f'(() => {{ {code}; imports.system.gc(); return 1; }})()')
            except GLib.Error as error:
                sys.exit(f'FAIL {name}: GNOME Shell stopped answering after {time.time() - start:.0f} s, {times} times ({error.message})')
            times += 1
        print('ok  ', name, times, 'times', flush=True)
finally: writer.kill()
