"""snip.py CASE SCALE: uses the snipping bar as a person would, with the pointer and the keyboard, and looks at what comes out."""
import glob, json, os, re, subprocess, sys, time
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, Gio, GLib

case, scale = sys.argv[1], int(sys.argv[2])
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
failed = []


def call(name, path, method, args=None, timeout=20000):
    interface, _, member = method.rpartition('.')
    return bus.call_sync(name, path, interface, member, args, None, Gio.DBusCallFlags.NONE, timeout, None).unpack()


def ev(code):
    ok, value = call('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell.Eval', GLib.Variant('(s)', (code,)))
    if not ok: raise RuntimeError(f'{value}: {code[:200]}')
    return json.loads(value) if value else None


def until(what, code, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        try:
            value = ev(code)
            if value: return value
        except (GLib.Error, RuntimeError): pass
        time.sleep(0.05)
    check(what, False, 'it never happened')


def check(what, good, detail=''):
    print('ok  ' if good else 'FAIL', what, detail, flush=True)
    if not good: failed.append(what)


def shot(name):
    call('org.gnome.Shell', '/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, f'/out/snip-{case}-{name}.png')))


now = 'imports.gi.GLib.get_monotonic_time()'
def point(x, y): ev(f'global.P.notify_absolute_motion({now}, {x * K}, {y * K})'); time.sleep(0.04)
def button(down): ev(f'global.P.notify_button({now}, 1, {down})'); time.sleep(0.04)
def click(x, y): point(x, y); button(1); button(0); time.sleep(0.15)
def drag(points):
    point(*points[0]); button(1)
    for place in points[1:]: point(*place)
    button(0)
def key(*values):
    for down, order in (1, values), (0, values[::-1]):
        for value in order: ev(f'global.KB.notify_keyval({now}, {value}, {down})')
    time.sleep(0.12)


SUPER, SHIFT, CONTROL, ESCAPE, ENTER, TAB, LEFT, RIGHT, DOWN = 0xffeb, 0xffe1, 0xffe3, 0xff1b, 0xff0d, 0xff09, 0xff51, 0xff53, 0xff54
snip = "global.SNIP"
bar = f"{snip}.overlay?._bar"
def open_bar():
    key(SUPER, SHIFT, ord('s')); until('the bar opens', f'!!({bar}?.mapped)')
    time.sleep(0.3)
def place(name):  # the middle of a tool of the bar
    return ev(f"""(() => {{ let found; const walk = a => {{ if (a.accessible_name === '{name}' && a.mapped && a.reactive) found = a; a.get_children().forEach(walk); }}; walk({snip}.overlay.actor);
      const [x, y] = found.get_transformed_position(); return [x + found.width / 2, y + found.height / 2]; }})()""")
def tool(name): click(*place(name))
def closed(what): until(what, f'!{snip}.overlay && !Main.uiGroup.get_children().some(a => a.name === "bonpland-snip")')
def text():
    ev("global.C = null; imports.gi.St.Clipboard.get_default().get_text(1, (_, text) => global.C = [text])")
    return until('the clipboard answers', 'global.C')[0]
folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or os.path.expanduser('~')
def files(): return set(glob.glob(f'{folder}/**/*.png', recursive=True))


def result(what, before, after=0):  # the new file, which must be the clipboard too
    end = time.time() + 8
    new = set()
    while time.time() < end and not (new := {f for f in files() - before if os.path.getsize(f) and os.path.getmtime(f) > after}): time.sleep(0.05)
    time.sleep(0.15)
    if len(new) != 1: check(what, False, f'files: {new}'); return None
    path = new.pop()
    ev("""global.C = null; const c = imports.gi.St.Clipboard.get_default(); global.M = c.get_mimetypes(1);
      c.get_content(1, 'image/png', (_, bytes) => global.C = [bytes ? imports.gi.GLib.compute_checksum_for_bytes(imports.gi.GLib.ChecksumType.SHA256, bytes) : ''])""")
    copied, mimes = until('the clipboard answers', 'global.C')[0], ev('global.M')
    saved = GLib.compute_checksum_for_data(GLib.ChecksumType.SHA256, open(path, 'rb').read())
    check(f'{what}: copied as PNG and saved', copied == saved and 'image/png' in mimes, f'{mimes} {os.path.relpath(path, folder)}')
    return GdkPixbuf.Pixbuf.new_from_file(path)


def pixel(image, x, y):  # in points of the screen
    x, y, n = int(x * S), int(y * S), image.get_n_channels()
    at = y * image.get_rowstride() + x * n
    return tuple(image.get_pixels()[at:at + n])
def near(a, b, room=6): return all(abs(x - y) <= room for x, y in zip(a, b))
def sized(what, image, width, height): check(f'{what}: size', image and (image.get_width(), image.get_height()) == (round(width * S), round(height * S)), f'{image and (image.get_width(), image.get_height())} for {width}x{height} at {S}')


# Boot, with the scale of the case.
until('GNOME Shell starts', '!Main.layoutManager._startingUp', 60)
display = ('org.gnome.Mutter.DisplayConfig', '/org/gnome/Mutter/DisplayConfig')
if scale > 1:
    W0 = ev('global.stage.width')
    serial, monitors, logical, properties = call(*display, 'org.gnome.Mutter.DisplayConfig.GetCurrentState')
    (connector, *_), modes, _ = monitors[0]
    layout = {'layout-mode': GLib.Variant('u', 1)} if properties.get('supports-changing-layout-mode') else {}
    call(*display, 'org.gnome.Mutter.DisplayConfig.ApplyMonitorsConfig', GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', (serial, 1, [(0, 0, float(scale), 0, True, [(connector, modes[0][0], {})])], layout)))
    until('the scale applies', f"global.stage.width < {W0} || imports.gi.St.ThemeContext.get_for_stage(global.stage).scale_factor === {scale}"); time.sleep(0.5)
ev('Main.overview.hide()'); time.sleep(1)
ev("""const C = imports.gi.Clutter; const seat = (C.get_default_backend ? C.get_default_backend() : global.stage.get_context().get_backend()).get_default_seat();
  global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); global.KB = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE)""")
if case == 'native':
    key(SUPER, SHIFT, ord('s')); until('the snipping bar of GNOME opens', 'Main.screenshotUI.visible'); time.sleep(0.5); shot('bar'); sys.exit(bool(failed))
until('the extension starts', "!!Main.extensionManager.lookup('bonpland@eyverop')?.stateObj?._parts", 20)
ev("""global.SNIP = Main.extensionManager.lookup('bonpland@eyverop').stateObj._parts[0]""")
W, H = ev('[global.stage.width, global.stage.height]')
two = case == 'two'
K = 1
U = ev("imports.gi.St.ThemeContext.get_for_stage(global.stage).scale_factor")
# A scene whose pixels are known: colours, and text. X is where the monitor in use starts.
X, MW, MH = (1920, 1600, 900) if two else (0, W, H)
print(f'stage {W}x{H}, widgets x{U}')
SCENE = {'red': (X + 100, 200, 300, 200, '#c81e3c'), 'blue': (X + 400, 200, 300, 200, '#1450c8')}
for x, y, w, h, colour in SCENE.values(): ev(f"Main.uiGroup.add_child(new imports.gi.St.Widget({{name: 'scene', x: {x}, y: {y}, width: {w}, height: {h}, style: 'background-color: {colour};'}}))")
ev(f"Main.uiGroup.add_child(new imports.gi.St.Label({{name: 'scene', x: {X + 100}, y: {500}, width: 640, height: 150, text: 'El veloz murciélago hindú comía feliz\\nThe quick brown fox jumps over 42 dogs\\nCall me at +57 300 123 4567', style: 'background-color: #fafafa; color: #222; padding: 14px; font: {round(15 / U)}px \"DejaVu Sans\";'}}))")
env = dict(os.environ, WAYLAND_DISPLAY='wayland-0', GDK_DEBUG='no-portals', GTK_A11Y='none')
window = subprocess.Popen([sys.executable, '-c', """
import gi; gi.require_version('Gtk', '4.0')
from gi.repository import Gdk, Gio, GLib, Gtk
Gtk.init(); css = Gtk.CssProvider(); css.load_from_data(b'window { background: #28a03c; }', -1) if Gtk.get_minor_version() < 12 else css.load_from_string('window { background: #28a03c; }')
Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 900)
for title in 'below', 'above':
    w = Gtk.Window(title=title, default_width=420, default_height=300); w.present()
icons = Gtk.Application(application_id='com.desktop.ding', flags=Gio.ApplicationFlags.NON_UNIQUE) # as the desktop icons start: not yet out of the taskbar
icons.connect('activate', lambda app: Gtk.ApplicationWindow(application=app, title='icons', default_width=120, default_height=80).present())
icons.run()"""], env=env)
until('windows open', "global.get_window_actors().filter(a => ['below', 'above', 'icons'].includes(a.meta_window.title)).length === 3", 40); time.sleep(1.5)
# Again until they are there: GNOME places a window when it is first shown, which on a slow computer comes after the first order.
until('the windows are in their places', f"""Object.entries({{below: [{X + 800}, 200], above: [{X + 1000}, 350], icons: [{X + 1450}, 780]}}).map(([title, [x, y]]) => {{
  const w = global.get_window_actors().map(a => a.meta_window).find(w => w.title === title), r = w.get_frame_rect(); w.move_frame(true, x, y); return r.x === x && r.y === y; }}).every(Boolean)"""); time.sleep(1)
S = 1

# Opening it, five times, until it is painted.
times = []
for _ in range(5):
    ev(f"""global.T = 0; const start = {now}; global.I = global.stage.connect('after-paint', () => {{
      if (!{bar}?.mapped || global.T) return; global.T = ({now} - start) / 1000; global.stage.disconnect(global.I); }});
      for (const k of [{SUPER}, {SHIFT}, {ord('s')}]) global.KB.notify_keyval(start, k, 1); for (const k of [{ord('s')}, {SHIFT}, {SUPER}]) global.KB.notify_keyval(start, k, 0);""")
    times.append(round(until('the bar is painted', 'global.T') or 9999)); time.sleep(0.5)
    if len(times) == 1:
        S = ev(f'{snip}.overlay._shot.scale'); print('pixels per point:', S)
        point(X + 500, 600); shot('bar')
    key(ESCAPE); closed('Escape closes it')
if case == 'one': check('opens in under 200 ms', sorted(times)[2] < 200, f'{times} ms')
else: print('  opens in', times, 'ms')  # 4K without a graphics card is slow for all of GNOME Shell

# Rectangle: half red and half blue.
point(X + 300, 600); before = files(); open_bar()
if two: check('the bar is on the monitor of the pointer', place('Rectangle')[0] > 1920)
start = time.time(); drag([(X + 300, 250), (X + 350, 280), (X + 500, 350)])
image = result('rectangle', before); print('  file and clipboard after', round(time.time() - start, 2), 's')
sized('rectangle', image, 200, 100)
if image: check('rectangle: pixels', near(pixel(image, 2, 50), (200, 30, 60)) and near(pixel(image, 98, 97), (200, 30, 60)) and near(pixel(image, 102, 2), (20, 80, 200)), f'{pixel(image, 98, 50)} {pixel(image, 102, 50)}')

if two: key(ESCAPE); closed('Escape after the rectangle')  # the second monitor changes where things are, not what each tool does
else:
    # Marks: a pen stroke, a highlighter stroke, one that is erased and one that is undone.
    drag([(X + 320, 270), (X + 330, 270), (X + 380, 270)])
    tool('Highlighter'); drag([(X + 420, 320), (X + 440, 320), (X + 480, 320)])
    tool('Pen'); drag([(X + 320, 330), (X + 340, 330), (X + 380, 330)])
    tool('Eraser'); drag([(X + 350, 320), (X + 350, 340)])
    tool('Pen'); tool('White'); drag([(X + 420, 270), (X + 480, 270)]); shot('marks')
    key(CONTROL, ord('z')); check('two marks stay', ev(f'{snip}.overlay._strokes.length') == 2, ev(f'{snip}.overlay._strokes.length'))
    changed = time.time(); time.sleep(0.02); start = time.time(); key(ENTER); closed('Enter finishes'); print('  closed after', round(time.time() - start, 2), 's')
    time.sleep(1.5); image = result('marks', before, changed)
    sized('marks', image, 200, 100)
    if image:
        check('marks: pen', near(pixel(image, 50, 20), (255, 69, 58)), pixel(image, 50, 20))
        check('marks: highlighter', near(pixel(image, 150, 70), (20 * .6 + 255 * .4, 80 * .6 + 214 * .4, 200 * .6 + 10 * .4)), pixel(image, 150, 70))
        check('marks: erased', near(pixel(image, 35, 80), (200, 30, 60)), pixel(image, 35, 80))
        check('marks: undone', near(pixel(image, 150, 20), (20, 80, 200)), pixel(image, 150, 20))

if not two:
    # Freeform: a triangle.
    before = files(); time.sleep(1); open_bar(); tool('Freeform')
    drag([(X + 150, 380), *[(X + 150 + i * 10, 380 - i * 16) for i in range(1, 11)], *[(X + 250 + i * 10, 220 + i * 16) for i in range(1, 11)], (X + 160, 380)])
    image = result('freeform', before); time.sleep(0.4); shot('freeform')
    sized('freeform', image, 200, 160)
    if image: check('freeform: only the inside', image.get_has_alpha() and pixel(image, 5, 5)[3] == 0 and near(pixel(image, 100, 100), (200, 30, 60, 255)), f'{pixel(image, 5, 5)} {pixel(image, 100, 100)}')
    key(ESCAPE); closed('Escape after a snip')

# Window: the one below, whole.
before = files(); time.sleep(1); open_bar(); tool('Window'); point(X + 830, 330); time.sleep(0.3); shot('window')
chosen = ev(f'{snip}.overlay._windows.map(w => w.actor.meta_window.title)'); check('window: only the ones of applications', sorted(chosen) == ['above', 'below'], chosen)
click(X + 830, 330)
frame = ev("(() => { const r = global.get_window_actors().map(a => a.meta_window).find(w => w.title === 'below').get_frame_rect(); return [r.width, r.height]; })()")
image = result('window', before); sized('window', image, *frame)
if image: check('window: whole, also under another', near(pixel(image, 30, frame[1] - 60), (40, 160, 60)) and near(pixel(image, frame[0] - 30, frame[1] - 30), (40, 160, 60)) and near(pixel(image, 30, frame[1] - 30)[3:], (255,)), f'{pixel(image, frame[0] - 30, frame[1] - 30)}')
time.sleep(0.3); shot('window-taken'); click(X + 60, 700); closed('a click outside finishes')

# Full screen.
before = files(); time.sleep(1); open_bar(); tool('Full screen'); image = result('full screen', before); sized('full screen', image, MW, MH)
if image: check('full screen: pixels', near(pixel(image, 200, 300), (200, 30, 60)) and near(pixel(image, 500, 300), (20, 80, 200)))
shot('screen'); key(ESCAPE); closed('Escape after the full screen')

if not two:
    # Only the keyboard: a rectangle, moved and made larger; and the tools with Tab.
    before = files(); time.sleep(1); open_bar(); key(RIGHT); key(RIGHT); key(SHIFT, DOWN); key(ENTER)
    image = result('keyboard', before); sized('keyboard', image, round(MW / 2), round(MH / 2) + 10); key(ESCAPE); closed('Escape after the keyboard')
    open_bar(); key(TAB); key(TAB); key(TAB); key(TAB)
    focus = ev('global.stage.get_key_focus()?.accessible_name'); shot('focus'); check('Tab goes through the tools', focus == 'Freeform', focus)
    key(ENTER); check('Enter chooses a tool', ev(f'{snip}.overlay._mode') == 'freeform'); key(ESCAPE); closed('Escape after the tools')

    # Colours.
    open_bar(); tool('Colour picker'); point(X + 398, 300); time.sleep(0.6); shot('colour')
    click(X + 398, 300); time.sleep(0.4); check('colour: copied', text() == '#C81E3C', text()); shot('colour-picked')
    tool('hsl(349, 74%, 45%)'); check('colour: HSL', text() == 'hsl(349, 74%, 45%)', text()); key(ESCAPE); closed('Escape after a colour')

    # Text.
    def read(wait=30):
        open_bar(); tool('Text extractor'); drag([(X + 95, 495), (X + 300, 560), (X + 745, 655)])
        start = time.time(); worst = 0
        while time.time() - start < wait:  # GNOME Shell must answer while tesseract works
            asked = time.time(); state = ev(f'{snip}.overlay?._state'); worst = max(worst, time.time() - asked)
            if state != 'waiting': break
            time.sleep(0.02)
        print('  read in', round(time.time() - start, 2), 's, GNOME Shell answers in', round(worst * 1000), 'ms at worst')
    read(); time.sleep(0.3); shot('text')
    got = text() or ''; check('text: copied by itself', 'The quick brown fox jumps over 42 dogs' in got and 'murciélago hindú comía feliz' in got and '+57 300 123 4567' in got, repr(got))
    words = ev(f'({snip}.overlay._words ?? []).map(w => [w.text, w.x, w.y, w.width, w.height])')
    at = {w[0]: w for w in words}
    if 'brown' in at and 'jumps' in at:
        a, b = at['brown'], at['jumps']; drag([(a[1] + 3, a[2] + a[4] / 2), (a[1] + 40, a[2] + a[4] / 2), (b[1] + b[3] - 3, b[2] + b[4] / 2)]); time.sleep(0.2)
        check('text: a drag copies its words', text() == 'brown fox jumps', repr(text())); shot('text-selected')
    else: check('text: words', False, words)
    tool('Copy automatically'); check('the choice is kept', ev(f'{snip}.copiesText') is False)
    if 'brown' in at: a = at['brown']; drag([(a[1] + 3, a[2] + 4), (a[1] + a[3] - 3, a[2] + 4)]); check('text: not copied without asking', text() == 'brown fox jumps', repr(text())); tool('Copy'); check('text: Copy', text() == 'brown', repr(text()))
    tool('Copy all'); check('text: Copy all', text() == got); tool('Copy automatically'); key(ESCAPE); closed('Escape after reading')
    open_bar(); tool('Text extractor'); drag([(X + 120, 220), (X + 200, 300), (X + 260, 380)]); until('no text: back to choosing', f"{snip}.overlay._state === 'choose'", 20); shot('no-text'); key(ESCAPE); closed('Escape without text')

# Recording: an area, a window and the screen, with something that moves.
ev(f"global.B = new imports.gi.St.Widget({{x: {X + 120}, y: 220, width: 40, height: 40, style: 'background-color: #ffffff;'}}); Main.uiGroup.add_child(global.B); global.R = imports.gi.GLib.timeout_add(0, 40, () => {{ global.B.x = {X + 120} + ({now} / 10000) % 200; return true; }})")
def video(what, width, height, choose, stop, frames=20):
    open_bar(); tool('Record'); choose(); closed(f'{what}: the bar leaves'); until(f'{what}: recording', f'!!{snip}.recording?.button', 25)
    file = ev(f'{snip}.recording?.file'); timer = until(f'{what}: three seconds', f"(() => {{ let t; const walk = a => {{ if (/^\\d+:\\d\\d$/.test(a.text ?? '')) t = a.text; a.get_children().forEach(walk); }}; walk({snip}.recording.button); return t >= '0:03' && t; }})()"); shot(what.replace(' ', '-'))
    stop(); until(f'{what}: stopped', f'!{snip}.recording')
    if not file: return
    path = file if os.path.isabs(file) else os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or os.path.expanduser('~'), file)
    probe, last, end = {}, None, time.time() + 8
    while time.time() < end and not (probe.get('streams') and probe == last):  # until the recorder has written all of it
        last = probe; time.sleep(0.3)
        probe = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_entries', 'stream=codec_name,width,height,nb_read_frames', '-of', 'json', path], capture_output=True, text=True).stdout or '{}')
    stream = (probe.get('streams') or [{}])[0]
    check(what, timer in ('0:03', '0:04', '0:05') and (stream.get('width'), stream.get('height')) == (width * S, height * S) and int(stream.get('nb_read_frames', 0)) > frames, f'timer {timer}, {stream} {os.path.basename(path)}')
def stop_button(): click(*ev(f'(() => {{ const b = {snip}.recording.button, [x, y] = b.get_transformed_position(); return [x + b.width / 2, y + b.height / 2]; }})()'))
video('record area', 600, 200, lambda: drag([(X + 100, 200), (X + 300, 300), (X + 701, 401)]), stop_button)
time.sleep(1); point(X + 500, 600); video('record screen', MW, MH, lambda: tool('Full screen'), lambda: key(SUPER, SHIFT, ord('s')))
dbus = lambda method, *args: call('org.freedesktop.DBus', '/org/freedesktop/DBus', f'org.freedesktop.DBus.{method}', *args)[0]
name = GLib.Variant('(s)', ('org.gnome.Shell.Screencast',))
if case == 'one':
    time.sleep(1); point(X + 830, 330); video('record window', *frame, lambda: (tool('Window'), click(X + 830, 330)), stop_button, 2)  # nothing moves in it
    # What is missing is said, and nothing breaks.
    notice = "Main.messageTray.getSources().flatMap(s => s.notifications).map(n => n.title + ': ' + n.body).join(' | ')"
    service = '/usr/share/dbus-1/services/org.gnome.Shell.Screencast.service'
    def recorder(there):  # moves its service and waits for the bus: it also runs for some seconds after a recording
        kept = f'/tmp/{os.path.basename(service)}'; subprocess.run(['sudo', 'mv', *((kept, service) if there else (service, kept))], check=True)
        call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus.ReloadConfig')
        try: there or os.kill(dbus('GetConnectionUnixProcessID', name), 15)
        except (GLib.Error, ProcessLookupError): pass  # it had already ended
        end = time.time() + 10
        while time.time() < end and (dbus('NameHasOwner', name), name.unpack()[0] in dbus('ListActivatableNames')) != (False, there): time.sleep(0.1)
        check(f"the recorder is {'back' if there else 'gone'}", time.time() < end)
    recorder(False)
    open_bar(); tool('Record'); drag([(X + 100, 200), (X + 300, 300), (X + 700, 400)]); time.sleep(2); told = ev(notice); shot('no-recorder')
    check('without the recorder, it says so', 'gstreamer' in told, told); recorder(True)
    subprocess.run('sudo mv /usr/bin/tesseract /tmp/', shell=True); read(5); time.sleep(0.3); told = ev(f'{snip}.overlay._tip.text'); shot('no-tesseract'); check('without tesseract, it says so', 'apt install' in told, told)
    subprocess.run('sudo mv /tmp/tesseract /usr/bin/', shell=True); key(ESCAPE); closed('Escape without tesseract')
ev('imports.gi.GLib.source_remove(global.R); global.B.destroy()')

# Turning the extension off leaves nothing: neither a recording nor the bar.
def again(on):
    ev(f"Main.extensionManager.{'enable' if on else 'disable'}Extension('bonpland@eyverop')"); time.sleep(1)
    if on: ev("global.SNIP = Main.extensionManager.lookup('bonpland@eyverop').stateObj._parts[0]")
# And the recorder that is leaving, which has the name and does not answer: here this test takes its place for a moment.
end = time.time() + 15
while dbus('NameHasOwner', name) and time.time() < end: time.sleep(0.1)
check('the recorder leaves by itself', dbus('RequestName', GLib.Variant('(su)', (*name.unpack(), 4))) == 1)
point(X + 500, 600); open_bar(); tool('Record'); drag([(X + 100, 200), (X + 300, 300), (X + 700, 400)]); time.sleep(0.6); dbus('ReleaseName', name); until('recording again', f'!!{snip}.recording?.button', 25); time.sleep(1)
again(False)
left = ev("(() => { const left = []; const walk = a => { if (/^bonpland-snip/.test(a.style_class ?? '')) left.push(a.style_class); a.get_children().forEach(walk); }; walk(global.stage); return left.join(' '); })()")
check('turned off while it records, nothing stays', left == '', left); again(True)
open_bar(); again(False)
left = ev("Main.uiGroup.get_children().filter(a => a.name === 'bonpland-snip').length + ' ' + Main.modalCount + ' ' + global.stage.get_key_focus()")
key(SUPER, SHIFT, ord('s')); time.sleep(0.5)
check('turned off, nothing stays', left.startswith('0 0 ') and ev(f'!{snip}.overlay'), left)
again(True); open_bar(); key(ESCAPE); closed('and on again')
window.kill()
print(f'{case}: {len(failed)} failed', failed)
sys.exit(bool(failed))
