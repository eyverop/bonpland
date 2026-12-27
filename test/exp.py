# TEMPORARY: can the extension keep a wheel click from the window?
import json, subprocess, time
def js(code):
    out = subprocess.run(['gdbus', 'call', '--session', '--timeout', '20', '-d', 'org.gnome.Shell', '-o', '/org/gnome/Shell', '-m', 'org.gnome.Shell.Eval', code], capture_output=True, text=True).stdout.strip()
    return out
print(js("""(() => { const C = imports.gi.Clutter; const seat = (C.get_default_backend?.() ?? global.stage.get_context().get_backend()).get_default_seat();
 global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); Main.overview.hide(); return 1; })()"""))
W = "global.get_window_actors().map(a => a.meta_window).filter(w => w.window_type !== 1)"
print(js(f"{W}[0].activate(global.get_current_time())"), js(f"{W}.map(w => w.title).join('|')"))
time.sleep(1)
print(js("(() => { const r = " + W + "[0].get_frame_rect(); global.X = r.x + r.width * 0.6; global.Y = r.y + r.height / 2; return [global.X, global.Y].join(' '); })()"))
def click(what):
    for _ in range(3): js("global.P.notify_absolute_motion(global.get_current_time() * 1000, global.X, global.Y)"); time.sleep(.2)
    for state in 'PRESSED', 'RELEASED': js(f"global.P.notify_button(global.get_current_time() * 1000, 2, imports.gi.Clutter.ButtonState.{state})"); time.sleep(.05)
    time.sleep(3)
    print(what, 'windows:', js(f"{W}.map(w => w.title).join('|')"), 'seen:', js("String(global.seen)"))
print(js("(() => { global.seen = []; global.stop = false; global.H = global.stage.connect('captured-event', (_, e) => { const C = imports.gi.Clutter, t = e.type(); if (t !== C.EventType.BUTTON_PRESS && t !== C.EventType.BUTTON_RELEASE) return false; global.seen.push(t === C.EventType.BUTTON_PRESS ? 'press' : 'release', e.get_button()); return global.stop; }); return 1; })()"))
js("global.stop = true"); click('stopped')
js("(() => { global.seen = []; global.stop = false; })()"); click('let through')
