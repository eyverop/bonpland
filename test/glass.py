"""glass.py: Liquid Glass and the look of the icons on a running GNOME Shell: each switch applies at once, the glass bends what is behind it,
and off it leaves nothing. Then the switches in Settings. With "shots", only pictures to look at."""
import json, os, statistics, subprocess, sys, time
from pathlib import Path
import gi
from gi.repository import Gio, GLib

if sys.argv[1:] == ['window']:  # with one in front, the widgets are glass
    gi.require_version('Gtk', '4.0')
    from gi.repository import Gtk
    Gtk.init(); Gtk.Window(title='window', default_width=900, default_height=560).present(); GLib.MainLoop().run()

gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf

bus = Gio.bus_get_sync(Gio.BusType.SESSION)
failed = []


def call(path, method, args):
    interface, _, member = method.rpartition('.')
    return bus.call_sync('org.gnome.Shell', path, interface, member, args, None, Gio.DBusCallFlags.NONE, 60000, None).unpack()


def ev(code):
    ok, value = call('/org/gnome/Shell', 'org.gnome.Shell.Eval', GLib.Variant('(s)', (code,)))
    if not ok: raise RuntimeError(f'{value}: {code[:200]}')
    return json.loads(value) if value else None


def check(what, good, detail=''):
    print('ok  ' if good else 'FAIL', what, detail, flush=True)
    if not good: failed.append(what)


def until(what, code, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        try:
            value = ev(code) if isinstance(code, str) else code()
            if value: return check(what, True) or value
        except (GLib.Error, RuntimeError): pass
        time.sleep(0.2)
    check(what, False, 'it never happened')


class Picture:
    def __init__(self, name):
        path = f'/out/glass-{name}.png'
        call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, path)))
        image = GdkPixbuf.Pixbuf.new_from_file(path)
        self.data, self.row, self.step, self.width, self.height = image.get_pixels(), image.get_rowstride(), image.get_n_channels(), image.get_width(), image.get_height()

    def at(self, x, y):
        i = int(y) * self.row + int(x) * self.step
        return tuple(self.data[i:i + 3])

    def box(self, x, y, width, height, step=2):
        return [self.at(i, j) for j in range(int(y), int(y + height), step) for i in range(int(x), int(x + width), step)]


now = 'imports.gi.GLib.get_monotonic_time()'
def point(x, y): ev(f'global.P.notify_absolute_motion({now}, {x}, {y})')
def key(value):
    for down in (1, 0): ev(f'global.K.notify_keyval({now}, {value}, {down})')
    time.sleep(0.6)


until('GNOME Shell starts', '!Main.layoutManager._startingUp && !!Main.extensionManager.lookup("bonpland@eyverop")?.stateObj?._parts', 60)
ev('Main.overview.hide()'); time.sleep(3)
ev("""const C = imports.gi.Clutter; const seat = (C.get_default_backend ? C.get_default_backend() : global.stage.get_context().get_backend()).get_default_seat();
  global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); global.K = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE);
  globalThis.all = (test, actor = global.stage) => [...(test(actor) ? [actor] : []), ...actor.get_children().flatMap(c => all(test, c))];
  globalThis.dock = () => all(a => a.name === 'd2daBackground' && a.mapped)[0] ?? all(a => a.has_style_class_name?.('dash-background') && a.mapped)[0];
  globalThis.box = a => [...a.get_transformed_position(), ...a.get_transformed_size()].map(Math.round);
  globalThis.icons = () => all(a => a instanceof imports.gi.St.Icon && a.mapped && a.get_transformed_position()[1] > 900 && a.get_transformed_size()[0] > 25);
  1""")
source = Gio.SettingsSchemaSource.new_from_directory(os.path.expanduser('~/.local/share/gnome-shell/extensions/bonpland@eyverop/schemas'), Gio.SettingsSchemaSource.get_default(), False)
ours = Gio.Settings.new_full(source.lookup('org.gnome.shell.extensions.bonpland', False), None, None)
look = Gio.Settings.new('org.gnome.desktop.interface')


def put(wait=1.5, **values):
    for name, value in values.items():
        name = name.replace('_', '-')
        ours[name] = value
    Gio.Settings.sync(); time.sleep(wait)


def scheme(dark):
    look['color-scheme'] = 'prefer-dark' if dark else 'default'
    Gio.Settings.sync(); time.sleep(4)


def scenes(name):
    point(960, 400); time.sleep(0.5)
    Picture(f'{name}-desktop')
    menus = [a for a in ('dateMenu', 'quickSettings') if ev(f'!!Main.panel.statusArea.{a}')]
    for menu in menus:
        ev(f'Main.panel.statusArea.{menu}.menu.open()'); time.sleep(1.2)
        Picture(f'{name}-{menu}')
        ev(f'Main.panel.statusArea.{menu}.menu.close()'); time.sleep(0.6)


until('the dock is there', '!!dock()', 20)
if sys.argv[1:] == ['shots']:
    print('monitor', ev('box(dock())'), ev('dock().get_theme_node().get_background_color().to_string?.() ?? "?"'), ev('dock().style ?? ""'), ev('dock().style_class ?? ""'))
    print('icons', ev('icons().map(i => [i.name ?? "", i.constructor.name, ...box(i)].join(" "))'))
    for dark in (False, True):
        tone = 'dark' if dark else 'light'
        scheme(dark)
        for style in ('clear', 'tinted'):
            put(glass_style=style); scenes(f'{tone}-{style}')
        put(glass_style='clear')
        window = subprocess.Popen([sys.executable, __file__, 'window']); time.sleep(3)
        for style in ('clear', 'tinted'): put(glass_style=style); Picture(f'{tone}-{style}-window')
        put(glass_style='clear', liquid_glass=False); Picture(f'{tone}-off-window'); put(liquid_glass=True); window.kill(); time.sleep(1)
        call('/org/gnome/Shell', 'org.gnome.Shell.ShowOSD', GLib.Variant('(a{sv})', ({'icon': GLib.Variant('s', 'audio-volume-high-symbolic'), 'level': GLib.Variant('d', 0.6)},))); time.sleep(0.7)
        Picture(f'{tone}-osd'); time.sleep(2)
        ev("Main.notify('Liquid Glass', 'A banner with something to read in it')"); time.sleep(1.2); Picture(f'{tone}-banner'); time.sleep(5)
        ev("const a = Main.uiGroup.get_children().find(a => a.name === 'searchLight'); const e = Main.extensionManager.lookup('search-light@icedman.github.com')?.stateObj; e?._toggle_search_light?.(); 1"); time.sleep(1.5)
        Picture(f'{tone}-search'); key(0xff1b)
        put(liquid_glass=False); scenes(f'{tone}-off'); put(liquid_glass=True)
        for style in ('dark', 'clear', 'tinted'):
            put(icon_style=style); Picture(f'{tone}-icons-{style}')
            if dark != (style == 'dark'):
                ev('Main.overview.showApps()'); time.sleep(2.5); Picture(f'{tone}-icons-{style}-apps'); ev('Main.overview.hide()'); time.sleep(1.5)
        put(icon_style='default')
    sys.exit()


# A wallpaper whose red tells the column and whose green tells the row: what the glass shows says where it took it from.
def ramp(path):
    line = bytearray(1920 * 3)
    line[0::3] = bytes(x * 255 // 1919 for x in range(1920)); line[2::3] = bytes([128]) * 1920
    data = bytearray()
    for y in range(1080):
        line[1::3] = bytes([y * 255 // 1079]) * 1920; data += line
    GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB, False, 8, 1920, 1080, 1920 * 3).savev(path, 'png', [], [])


def surfaces():
    return ev("all(a => a.mapped && a.get_paint_opacity() > 0 && a.get_effects?.().some(e => /refraction|kawase|gaussian/i.test(e.constructor.name + (e.get_name() ?? '')))).map(a => [a.constructor.name, a.name ?? '', ...box(a)].join(' '))")


def spread(pixels):  # how much colour there is
    return statistics.mean(max(p) - min(p) for p in pixels)


def difference(a, b, box):
    return statistics.mean(abs(i - j) for p, q in zip(a.box(*box), b.box(*box)) for i, j in zip(p, q))


def busy():  # the time of the processor that GNOME Shell and its drawing threads have used, in ms
    pid = subprocess.run(['pgrep', '-xo', 'gnome-shell'], capture_output=True, text=True, check=True).stdout.strip()
    return sum(map(int, Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[11:13])) * 1000 / os.sysconf('SC_CLK_TCK')


def cost(frames=80):  # of drawing the whole screen once: there is no graphics card here
    start = busy()
    ev("""globalThis.done = false; let left = %d; const s = global.stage;
      const id = s.connect('after-paint', () => { if (--left) s.queue_redraw(); else { s.disconnect(id); globalThis.done = true; } }); s.queue_redraw(); 1""" % frames)
    until(f'{frames} frames are drawn', 'done', 90)
    return (busy() - start) / frames


background = Gio.Settings.new('org.gnome.desktop.background')
before = {name: background[name] for name in ('picture-uri', 'picture-uri-dark', 'picture-options')}
ramp('/tmp/ramp.png')
for name in ('picture-uri', 'picture-uri-dark'): background[name] = 'file:///tmp/ramp.png'
background['picture-options'] = 'stretched'
scheme(False)
point(960, 400)
ev('globalThis.O = [all(a => a.name === "d2daBackground")[0]?.get_parent().renderArea, all(a => a.name === "dashtodockDashContainer")[0]].filter(a => a); O.forEach(a => a.set_opacity(0)); 1')
x, y, w, h = ev('box(dock())'); middle = y + h // 2
print('the dock is at', x, y, w, h)


def bend(picture):  # how far from its place the glass takes what it shows, near its left end: 0 is a flat pane
    red = lambda at: picture.at(at, middle)[0] - picture.at(at, middle)[2] # the light of the edge is white
    left, right = x + w * 0.3, x + w * 0.7
    slope = (red(right) - red(left)) / (right - left)
    if abs(slope) < 0.005: return 0
    return max(abs((red(x + i) - red(left)) / slope - (x + i - left)) for i in range(3, 16))


put(liquid_glass=True, glass_style='clear', glass_blur=0)
clear = Picture('ramp-clear'); check('the glass bends what is behind its edge', bend(clear) > 40, f'{bend(clear):.0f} px')
on = surfaces(); check('the dock and the widgets are glass', len(on) > 0, on)
put(glass_style='tinted'); tinted = Picture('ramp-tinted')
show = lambda p: abs(p.at(x + w * 0.7, middle)[0] - p.at(x + w * 0.3, middle)[0])
check('tinted shows less of it than clear', show(tinted) < show(clear) * 0.75, f'{show(clear)} and {show(tinted)}')
put(glass_style='clear', glass_blur=100); blurred = Picture('ramp-blurred')
check('the blur changes the picture', difference(clear, blurred, (x, y, w, h)) > 0.2, f'{difference(clear, blurred, (x, y, w, h)):.2f}')
put(glass_blur=30); glass = cost()
put(liquid_glass=False); off = Picture('ramp-off'); plain = cost()
check('off, there is no effect left', not surfaces(), surfaces())
check('off, nothing is bent', bend(off) < 20, f'{bend(off):.0f} px')
print(f'    a frame of the whole screen takes {plain:.0f} ms of processor without glass, {glass:.0f} ms with it')
put(liquid_glass=True, glass_blur=0); check('on again, it is as before', difference(clear, Picture('ramp-back'), (x, y, w, h)) < 0.5)
ev('O.forEach(a => a.set_opacity(255)); 1')

grey = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 64, 64); grey.fill(0x808080ff); grey.savev('/tmp/grey.png', 'png', [], [])
for name in ('picture-uri', 'picture-uri-dark'): background[name] = 'file:///tmp/grey.png'
time.sleep(2)
put(icon_style='default'); area = (x + 8, y + 8, w - 16, h - 16)
usual = Picture('icons-default'); colour = spread(usual.box(*area))
put(icon_style='tinted', icon_tint='red'); red = Picture('icons-red'); pixels = red.box(*area)
warm = lambda p: statistics.mean(i[0] - max(i[1], i[2]) for i in p.box(*area))
check('tinted icons take the colour', warm(red) > warm(usual) + 15, f'{warm(usual):.0f} and {warm(red):.0f}')
put(icon_tint='blue'); check('and another one at once', difference(red, Picture('icons-blue'), area) > 10)
put(icon_style='clear'); clear = Picture('icons-clear')
check('clear icons lose their colour', spread(clear.box(*area)) < colour * 0.3, f'{colour:.0f} and {spread(clear.box(*area)):.0f}')
put(icon_style='dark'); check('dark icons are darker', statistics.mean(map(sum, Picture('icons-dark').box(*area))) < statistics.mean(map(sum, usual.box(*area))) - 20)
ev('Main.overview.showApps(); 1'); time.sleep(2)
dressed = "all(a => a.get_effect?.('bonpland-icon')).length"
check('the icons of Applications too', ev(dressed) > 8, ev(dressed))
ev('Main.overview.hide(); 1'); time.sleep(1.5)
ev("Main.extensionManager.disableExtension('bonpland@eyverop'); 1"); time.sleep(2)
check('without the extension nothing stays on the icons', ev(dressed) == 0)
ev("Main.extensionManager.enableExtension('bonpland@eyverop'); 1"); time.sleep(5)
check('and its settings come back with it', ev(dressed) > 0 and ours['icon-style'] == 'dark')
put(icon_style='default', icon_tint='accent', glass_blur=0)
check('with the default look there is no effect on them', ev(dressed) == 0)
check('and they are as before', difference(usual, Picture('icons-back'), area) < 1.5, f"{difference(usual, Picture('icons-back'), area):.2f}")
ours.reset('glass-blur')

# The sidebars of the windows: the wallpaper shows through them, and only there.
def wall(name, colour):
    plain = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 64, 64); plain.fill(colour << 8 | 255); plain.savev(f'/tmp/{name}.png', 'png', [], [])
    for key_ in ('picture-uri', 'picture-uri-dark'): background[key_] = f'file:///tmp/{name}.png'
    Gio.Settings.sync(); time.sleep(3)


def light(colour): return sum(k * ((c / 255 / 12.92) if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4) for k, c in zip((0.2126, 0.7152, 0.0722), colour))
def average(pixels): return tuple(statistics.mean(p[i] for p in pixels) for i in range(3))
def far(a, b): return max(abs(i - j) for i, j in zip(a, b))
def window(name): return f"global.get_window_actors().map(a => a.meta_window).find(w => /{name}/i.test(w.get_wm_class() ?? ''))"


def program(name, command):
    started = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    until(f'{name} opens', f'!!{window(name)}', 40); time.sleep(3)
    ev(f'(() => {{ const w = {window(name)}; w.unmaximize?.(3); w.move_resize_frame(true, 460, 180, 1000, 640); w.activate(global.get_current_time()); }})()'); time.sleep(2)
    point(1900, 1000)
    return started


def frame(name): return ev(f'(() => {{ const r = {window(name)}.get_frame_rect(); return [r.x, r.y, r.width, r.height]; }})()')
def low_left(p, name): X, Y, W, H = frame(name); return average(p.box(X + 60, Y + H - 50, 80, 30))   # under the list of the sidebar
def low_right(p, name): X, Y, W, H = frame(name); return average(p.box(X + W - 160, Y + H - 50, 80, 30))


for dark in (False, True):
    tone = 'dark' if dark else 'light'; scheme(dark)
    subprocess.run(['nautilus', '-q'], stderr=subprocess.DEVNULL); time.sleep(2)
    wall('red', 0xd01818)
    files = program('nautilus', ['nautilus', str(Path.home())]); red = Picture(f'sidebar-{tone}-red')
    wall('blue', 0x1830d0); blue = Picture(f'sidebar-{tone}-blue')
    check(f'{tone}: the wallpaper shows through the sidebar of Files', far(low_left(red, 'nautilus'), low_left(blue, 'nautilus')) > 20, [low_left(red, 'nautilus'), low_left(blue, 'nautilus')])
    check(f'{tone}: and not through its content', far(low_right(red, 'nautilus'), low_right(blue, 'nautilus')) < 2, low_right(red, 'nautilus'))
    X, Y, W, H = frame('nautilus')
    for picture, where in ((red, 'red'), (blue, 'blue')): # inside the round corner as outside the window, shadow and all
        gaps = [far(picture.at(X + (3 if left else W - 4), Y + (2 if top else H - 3)), picture.at(X + (-2 if left else W + 1), Y + (2 if top else H - 3))) for left in (1, 0) for top in (1, 0)]
        check(f'{tone}: its corners are clean over {where}', max(gaps) < 14, gaps)
    worst = 9999
    for name, colour in (('white', 0xffffff), ('black', 0)):
        wall(name, colour); p = Picture(f'sidebar-{tone}-{name}'); behind = low_left(p, 'nautilus'); X, Y, W, H = frame('nautilus')
        chosen = max(far(p.at(X + 180, Y + down), behind) for down in range(60, 420, 6)) # right of the names
        check(f'{tone}: the chosen row shows over {name}', chosen > 8, f'{chosen:.0f}')
        ink = tuple((255 * 0.87 if dark else 0) + c * (0.13 if dark else 0.15) for c in behind)
        a, b = sorted((light(ink), light(behind)), reverse=True); worst = min(worst, (a + 0.05) / (b + 0.05))
    check(f'{tone}: its names can be read over any wallpaper', worst >= 4.5, f'{worst:.1f}')
    for name in ('picture-uri', 'picture-uri-dark'): background[name] = before[name]
    time.sleep(3); Picture(f'sidebar-{tone}-files')
    ev(f'(() => {{ const w = {window("nautilus")}; try {{ w.maximize(3); }} catch {{ w.maximize(); }} }})()'); time.sleep(2); Picture(f'sidebar-{tone}-maximized')
    ev(f'(() => {{ const w = {window("nautilus")}; try {{ w.unmaximize(3); }} catch {{ w.unmaximize(); }} }})()'); time.sleep(2)
    ev('Main.overview.show()'); time.sleep(2.5); Picture(f'sidebar-{tone}-overview'); ev('Main.overview.hide()'); time.sleep(1.5)
    wall('red', 0xd01818); put(liquid_glass=False); red = low_left(Picture(f'sidebar-{tone}-off'), 'nautilus'); wall('blue', 0x1830d0); blue = low_left(Picture(f'sidebar-{tone}-off-blue'), 'nautilus')
    check(f'{tone}: without Liquid Glass the sidebar is solid', far(red, blue) < 3, [red, blue]); put(liquid_glass=True)
    subprocess.run(['nautilus', '-q'], stderr=subprocess.DEVNULL); time.sleep(1.5)
    for name in ('picture-uri', 'picture-uri-dark'): background[name] = before[name]
    settings = program('settings', ['/usr/bin/gnome-control-center', 'mouse']); Picture(f'sidebar-{tone}-settings'); settings.kill(); time.sleep(1.5)
    calculator = program('calculator', ['gnome-calculator']); wall('red', 0xd01818); red = Picture(f'solid-{tone}-red'); X, Y, W, H = frame('calculator')
    wall('blue', 0x1830d0); blue = Picture(f'solid-{tone}-blue'); inside = (X + 24, Y + 24, W - 48, H - 48)
    check(f'{tone}: a window without a sidebar is solid', difference(red, blue, inside) < 1, f'{difference(red, blue, inside):.2f}'); calculator.kill(); time.sleep(1)
listed = "(() => { const s = imports.gi.Gio.SettingsSchemaSource.new_from_directory(Main.extensionManager.lookup('blur-my-shell@aunetx').dir.get_child('schemas').get_path(), null, false); return new imports.gi.Gio.Settings({settings_schema: s.lookup('org.gnome.shell.extensions.blur-my-shell.applications', false)}).get_strv('whitelist'); })()"
check('an application that was not in the list is now', any('alculator' in name for name in ev(listed)), ev(listed))
for name, value in before.items(): background[name] = value

# Settings.
if os.path.exists('/usr/local/bin/gnome-control-center'):
    look['toolkit-accessibility'] = True
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi

    def tree(node, depth=0):
        if node is None or depth > 40: return
        yield node
        for i in range(min(node.get_child_count(), 200)): yield from tree(node.get_child_at_index(i), depth + 1)

    def seen():
        desktop = Atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            app = desktop.get_child_at_index(i)
            if app and any(name in (app.get_name() or '') for name in ('control-center', 'Settings')): yield from tree(app)

    def switch():
        for node in seen():
            try:
                if node.get_name() == 'Liquid Glass' and node.get_role_name() in ('switch', 'toggle button', 'check box', 'list item'): return node # its title has the same name
            except GLib.Error: pass

    def close():
        subprocess.run(['pkill', '-x', 'gnome-control-c']); time.sleep(2)
    ways = {
        'from a terminal': lambda: subprocess.Popen(['gnome-control-center', 'background']),
        'by D-Bus': lambda: bus.call_sync('org.gnome.Settings', '/org/gnome/Settings', 'org.gtk.Actions', 'Activate',
            GLib.Variant('(sava{sv})', ('launch-panel', [GLib.Variant('(sav)', ('background', []))], {})), None, Gio.DBusCallFlags.NONE, 20000, None),
        'from the desktop': lambda: ev("imports.gi.Shell.AppSystem.get_default().lookup_app('gnome-background-panel.desktop').activate(); 1"),
    }
    def page(name): # the window, without the clock
        return Picture(f'settings-{name}').box(480, 150, 960, 620, 4)
    def differ(a, b): return sum(max(abs(i - j) for i, j in zip(p, q)) > 24 for p, q in zip(a, b)) / len(a)
    for name, way in ways.items():
        close(); way(); time.sleep(5)
        if name == 'by D-Bus': # accessibility does not see this one: it has to look like the one that has the switch
            until(f'Settings, {name}, has the switch', lambda: differ(page('D-Bus'), first) < 0.02, 15); continue
        found = until(f'Settings, {name}, has the switch', switch, 15)
        shown = page(name.split()[-1])
        if name == 'from a terminal': first = shown
    def click(node):
        box = node.get_extents(Atspi.CoordType.WINDOW); left, top = ev('(() => { const r = global.display.focus_window.get_frame_rect(); return [r.x, r.y]; })()')
        point(left + box.x + box.width / 2, top + box.y + box.height / 2); time.sleep(0.3)
        for down in (1, 0): ev(f'global.P.notify_button({now}, 1, {down})'); time.sleep(0.1)
        time.sleep(1.5)
    if found:
        click(found)
        check('it turns the glass off', not ours['liquid-glass'] and not surfaces())
        click(found); check('and on', ours['liquid-glass'])
    close(); subprocess.Popen(['/usr/bin/gnome-control-center', 'background']); time.sleep(6)
    check('without our module Settings opens too', any(True for _ in seen()) and not switch()); plain = differ(page('plain'), first); check('and it looks different', plain > 0.03, round(plain, 3)); close()

sys.exit(bool(failed))
