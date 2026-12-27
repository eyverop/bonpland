"""Drives a headless GNOME Shell like a person and records each scene from Mutter's screen cast.

Without a GPU the compositor cannot keep 60 frames, so its animations run SLOW times slower, the script
moves and types as slowly, and the edit speeds the clip up by the same number (meta.json).
"""
import json, math, os, random, signal, subprocess, sys, time, traceback
from pathlib import Path
from gi.repository import Gio, GLib

OUT, HOME = Path('/out'), Path.home()
SCALE, SLOW = int(os.environ['SCALE']), float(os.environ['SLOW'])
BUS = Gio.bus_get_sync(Gio.BusType.SESSION)
META, shell, pace = {}, None, 1.0
ONLY = os.environ.get('ONLY', '').split()
random.seed(7)


def dbus(name, path, iface, method, args=None, timeout=60000):
    return BUS.call_sync(name, path, iface, method, args, None, Gio.DBusCallFlags.NONE, timeout, None).unpack()


def ev(js):
    ok, out = dbus('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval', GLib.Variant('(s)', (js,)))
    if not ok:
        print('eval failed:', js[:90], out)
        return None
    return json.loads(out) if out else None


def w(seconds):  # seconds of the finished film
    time.sleep(seconds * pace)


def sh(command, **kw):
    return subprocess.run(command, shell=True, capture_output=True, text=True, **kw).stdout.strip()


def run(*command):
    subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=open(OUT / 'apps.log', 'a'), start_new_session=True)


def shot(name):
    dbus('org.gnome.Shell', '/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot', 'Screenshot',
         GLib.Variant('(bbs)', (False, False, f'/out/{name}.png')))


# --- the person at the computer
at = [960.0, 700.0]


def point(x, y):
    at[:] = x, y
    ev(f'global.P.notify_absolute_motion(GLib.get_monotonic_time(), {x}, {y})')


def move(x, y, dur=0.6):
    x0, y0 = at
    bend = min(60, math.hypot(x - x0, y - y0) * 0.08)
    start = time.monotonic()
    while (k := (time.monotonic() - start) / (dur * pace)) < 1:
        e = k * k * k * (k * (6 * k - 15) + 10)  # minimum jerk, as a hand moves
        point(x0 + (x - x0) * e, y0 + (y - y0) * e - bend * math.sin(math.pi * e))
        time.sleep(1 / 40)
    point(x, y)


def button(down, which=1):
    ev(f'global.P.notify_button(GLib.get_monotonic_time(), {which}, {int(down)})')


def click(x=None, y=None, dur=0.6):
    if x is not None:
        move(x, y, dur)
    w(0.12)
    button(True)
    time.sleep(0.08)  # real time: held as long as a slowed step, the dock takes it for a long press and opens its menu
    button(False)
    w(0.15)


def key(value, down):
    ev(f'global.KB.notify_keyval(GLib.get_monotonic_time(), {value}, {int(down)})')


NAMES = {'super': 0xffeb, 'shift': 0xffe1, 'ctrl': 0xffe3, 'alt': 0xffe9, 'tab': 0xff09, 'enter': 0xff0d, 'esc': 0xff1b, 'f4': 0xffc1, 'up': 0xff52}


def chord(combo):
    keys = [NAMES.get(k, ord(k[0])) for k in combo.split('+')]
    for k in keys:
        key(k, True)
        time.sleep(0.05)
    for k in reversed(keys):
        key(k, False)
        time.sleep(0.05)
    w(0.25)


def type_(text, cps=16):
    for c in text:
        value = 0xff0d if c == '\n' else ord(c) if ord(c) < 256 else 0x1000000 + ord(c)
        key(value, True)
        key(value, False)
        w(random.uniform(0.6, 1.4) / cps)


def centre(js_actor):
    r = ev(f'(() => {{ const a = {js_actor}; if (!a) return null; const [x, y] = a.get_transformed_position(), [w_, h] = a.get_transformed_size(); return [x + w_ / 2, y + h / 2]; }})()')
    if not r:
        print('not on screen:', js_actor[:100])
    return r


def labelled(text):  # the centre of a visible label of the shell
    return centre(f"(() => {{ let found; const walk = a => {{ if (a.mapped && a.text === {json.dumps(text)}) found ??= a; a.get_children().forEach(walk); }}; walk(Main.uiGroup); return found; }})()")


def dock_icon(app):
    return centre(f"(() => {{ let found; const walk = a => {{ if (a.mapped && (a._delegate?.app?.get_id() ?? '').toLowerCase().includes('{app}') && a.get_transformed_size()[0] > 8) found ??= a; a.get_children().forEach(walk); }}; walk(Main.uiGroup); return found; }})()")


WIN = "global.get_window_actors().map(a => a.meta_window).filter(w => (w.get_wm_class() || '').toLowerCase().includes('%s')).pop()"


def has(app):
    return ev(f'!!{WIN % app}')


def place(app, x, y, width, height, timeout=120):
    end = time.monotonic() + timeout
    while not has(app):
        if time.monotonic() > end:
            raise RuntimeError(f'{app} did not open')
        time.sleep(0.3)
    w(0.4)
    ev(f'{{ const w_ = {WIN % app}; w_.unmaximize?.(3); w_.move_resize_frame(true, {x}, {y}, {width}, {height}); w_.activate(global.get_current_time()); }}')


def frame(app):
    return ev(f'(() => {{ const r = {WIN % app}.get_frame_rect(); return [r.x, r.y, r.width, r.height]; }})()')


def closeall():
    ev('global.get_window_actors().map(a => a.meta_window).filter(w => w.window_type === 0 && !w.skip_taskbar).forEach(w => w.delete(global.get_current_time()))')
    time.sleep(3)


# --- the camera
HIDE = "for (const n of ['screenSharing', 'screenRecording']) { const i = Main.panel.statusArea[n]; if (i) { i.container.opacity = 0; i.container.width = 0; i.opacity = 0; } }"
class Record:
    def __init__(self, name, slow=SLOW, apart=False):  # apart: not in the user's list of processes
        self.name, self.slow = name, slow
        self.who = ['sudo', f'XDG_RUNTIME_DIR={os.environ["XDG_RUNTIME_DIR"]}'] if apart else []

    def __enter__(self):
        global pace
        pace = self.slow
        ev(f'St.Settings.get().slow_down_factor = {self.slow}')
        cast = ('org.gnome.Mutter.ScreenCast', 'org.gnome.Mutter.ScreenCast')
        self.session = dbus(cast[0], '/org/gnome/Mutter/ScreenCast', cast[1], 'CreateSession', GLib.Variant('(a{sv})', ({},)))[0]
        stream = dbus(cast[0], self.session, cast[1] + '.Session', 'RecordMonitor',
                      GLib.Variant('(sa{sv})', ('Meta-0', {'cursor-mode': GLib.Variant('u', 1)})))[0]
        node = []
        sub = BUS.signal_subscribe(cast[0], cast[1] + '.Stream', 'PipeWireStreamAdded', stream, None, Gio.DBusSignalFlags.NONE,
                                   lambda *a: node.append(a[5].unpack()[0]))
        dbus(cast[0], self.session, cast[1] + '.Session', 'Start')
        context, end = GLib.MainContext.default(), time.monotonic() + 20
        while not node and time.monotonic() < end:
            context.iteration(False)
            time.sleep(0.02)
        BUS.signal_unsubscribe(sub)
        if not node:
            raise RuntimeError('no PipeWire stream')
        self.gst = subprocess.Popen(
            [*self.who, 'gst-launch-1.0', '-q', '-e', 'pipewiresrc', f'path={node[0]}', 'do-timestamp=true', 'keepalive-time=60', '!',
             'videoconvert', '!', 'videorate', '!', 'video/x-raw,format=I420,framerate=30/1', '!', 'queue', 'max-size-buffers=60', '!',
             'x264enc', 'speed-preset=ultrafast', 'pass=quant', 'quantizer=15', '!', 'matroskamux', '!', 'filesink',
             f'location=/out/{self.name}.mkv'], stderr=open(OUT / 'gst.log', 'a'))
        time.sleep(0.5)
        ev(HIDE)  # the sharing indicator is the camera's, not the product's
        w(0.4)
        self.start = time.monotonic()
        META[self.name] = {'slow': self.slow, 'marks': {}}
        return self

    def mark(self, label):  # where something happens, in seconds of the film
        META[self.name]['marks'][label] = round((time.monotonic() - self.start) / self.slow + 0.4, 2)

    def __exit__(self, *error):
        global pace
        w(0.5)
        self.gst.send_signal(signal.SIGINT)
        try:
            self.gst.wait(60)
        except subprocess.TimeoutExpired:
            self.gst.kill()
        dbus('org.gnome.Mutter.ScreenCast', self.session, 'org.gnome.Mutter.ScreenCast.Session', 'Stop')
        ev('St.Settings.get().slow_down_factor = 1')
        pace = 1.0
        (OUT / 'meta.json').write_text(json.dumps(META, indent=1))
        shot(f'end-{self.name}')
        print('recorded', self.name, META[self.name])


# --- the session
def boot(log):
    global shell
    if shell:
        shell.terminate()
        shell.wait(60)
        time.sleep(3)
    shell = subprocess.Popen(['gnome-shell', '--headless', '--unsafe-mode', '--virtual-monitor', f'{1920 * SCALE}x{1080 * SCALE}'],
                             stdout=open(OUT / log, 'w'), stderr=subprocess.STDOUT)
    for _ in range(90):
        time.sleep(1)
        try:
            if ev('Main.layoutManager._startingUp') is False:
                break
        except GLib.Error:
            pass
    print(sh(f'gdctl set --layout-mode logical --logical-monitor --primary --scale {SCALE} --monitor Meta-0 2>&1'))
    time.sleep(3)
    ev("globalThis.St = imports.gi.St; globalThis.GLib = imports.gi.GLib; globalThis.C = imports.gi.Clutter; const s = (C.get_default_backend ? C.get_default_backend() : global.stage.get_context().get_backend()).get_default_seat();"
       "global.P = s.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); global.KB = s.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE); St.Settings.get().uninhibit_animations()")
    ev('Main.overview.hide()')
    sh('systemctl --user daemon-reload; systemctl --user reset-failed; systemctl --user stop "xdg-desktop-portal*"; systemctl --user start capture-session')
    time.sleep(5)
    ev('Main.messageTray.getSources().forEach(s => s.destroy())')
    point(960, 700)
    print('booted; stage', ev('global.stage.width'), ev('Main.extensionManager.getUuids().map(u => u.split("@")[0] + "=" + Main.extensionManager.lookup(u).state).join(" ")'))


def tidy():  # the red icon of --unsafe-mode is ours, not the product's; the clock reads like a launch
    ev("Main.panel.statusArea.quickSettings._unsafeMode?.hide(); Main.panel.statusArea.quickSettings._unsafeMode?.set({width: 0});"
       "{ const l = Main.panel.statusArea.dateMenu._clockDisplay, t = 'Sun Dec 27  9:41'; l._still ??= l.connect('notify::text', () => { if (l.text !== t) l.text = t; }); l.text = t; }")


def terminal():
    run('ptyxis', '--new-window') if sh('command -v ptyxis') else run('gnome-terminal')
    term = 'ptyxis' if sh('command -v ptyxis') else 'terminal'
    place(term, 410, 220, 1100, 640)
    return term


def scene(function):
    name = function.__name__
    if ONLY and name not in ONLY:
        return
    try:
        closeall()
        tidy()
        function()
    except Exception:
        print('SCENE FAILED', name)
        traceback.print_exc()
        shot(f'fail-{name}')


def install():
    boot('shell-before.log')
    ev("Main.panel.statusArea.quickSettings._unsafeMode?.hide()")
    with Record('before', 1) as r:
        w(2)
    sh("gsettings set org.gnome.Ptyxis use-system-font false; gsettings set org.gnome.Ptyxis font-name 'Ubuntu Mono 17'")
    term = terminal()
    w(3)
    with Record('install', 1) as r:
        w(0.6)
        type_('curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash', 34)
        w(0.5)
        r.mark('enter')
        chord('enter')
        w(7)
    if not Path('/tmp/served').exists():
        raise SystemExit('the terminal did not serve the install.sh of this ref: it would record the public one')
    end = time.monotonic() + 900
    while not Path('/tmp/installed').exists() and time.monotonic() < end:
        time.sleep(30)
        shot('progress')
    print('install ended:', Path('/tmp/installed').exists())
    w(3)
    with Record('installed', 1):
        w(3)
    closeall()


def lamp_patch():
    # A recording paints off screen without clearing the depth, which leaves the deformed window out.
    # https://github.com/hermes83/compiz-alike-magic-lamp-effect/pull/24  Only in this container.
    for p in HOME.glob('.local/share/gnome-shell/extensions/compiz-alike-magic-lamp-effect@*/extension.js'):
        s = p.read_text()
        mark = '    vfunc_set_actor(actor) {'
        if s.count(mark) != 1:
            return print('lamp: the extension changed, not patched')
        s = s.replace(mark, """    vfunc_paint(node, paintContext, flags) {
        const fb = paintContext.get_framebuffer(), stage = this.actor?.get_stage();
        if (fb && stage && !stage.peek_stage_views().some(v => v.get_framebuffer() === fb)) fb.clear4f(Cogl.BufferBit.DEPTH, 0, 0, 0, 0);
        super.vfunc_paint(node, paintContext, flags);
    }

""" + mark)
        # Its timeline ignores slow_down_factor: at full speed the whole effect fits between two frames.
        length = 'this.DURATION = this.settingsData.DURATION.get();'
        if s.count(length) != 1:
            return print('lamp: the extension changed, not slowed down')
        s = s.replace(length, length[:-1] + ' * Slow.Settings.get().slow_down_factor;')
        p.write_text(s.replace("import Clutter from 'gi://Clutter';", "import Clutter from 'gi://Clutter';\nimport Cogl from 'gi://Cogl';\nimport Slow from 'gi://St';", 1))
        print('lamp: patched')


STILL = 100


class Stills:  # what is over in half a second: in 4K without a GPU one frame of it takes longer, so each is a picture of a clock STILL times slower
    def __init__(self, name):
        self.name, self.t, self.times = name, 0, []

    def snap(self, when=None):
        self.times.append(round(self.t if when is None else when, 4))
        dbus('org.gnome.Shell', '/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot', 'Screenshot',
             GLib.Variant('(bbs)', (True, False, f'/tmp/{self.name}-{len(self.times):04d}.png')))

    def hold(self, seconds):
        self.snap()
        self.t += seconds

    def path(self, x, y, dur):
        (x0, y0), n = at, round(dur * 30)
        for i in range(1, n + 1):
            k = i / n
            e = k * k * k * (k * (6 * k - 15) + 10)
            point(x0 + (x - x0) * e, y0 + (y - y0) * e - min(60, math.hypot(x - x0, y - y0) * 0.08) * math.sin(math.pi * e))
            time.sleep(0.05)
            self.snap()
            self.t += 1 / 30

    def effect(self, seconds):  # of a click where the pointer is
        ev(f'St.Settings.get().slow_down_factor = {STILL}')
        button(True)
        time.sleep(0.08)
        button(False)
        start = time.monotonic()
        while (now := (time.monotonic() - start) / STILL) < seconds:
            self.snap(self.t + now)
        ev('St.Settings.get().slow_down_factor = 1')
        self.t += seconds
        time.sleep(1.5)

    def save(self):
        META[self.name] = {'times': self.times, 'length': round(self.t, 3)}
        (OUT / 'meta.json').write_text(json.dumps(META, indent=1))
        print(self.name, len(self.times), 'pictures of', round(self.t, 2), 's')
        subprocess.run(['gst-launch-1.0', '-q', 'multifilesrc', f'location=/tmp/{self.name}-%04d.png', 'index=1', 'caps=image/png,framerate=30/1', '!',
                        'pngdec', '!', 'videoconvert', '!', 'video/x-raw,format=I420', '!', 'x264enc', 'speed-preset=veryfast', 'pass=quant', 'quantizer=8', '!',
                        'matroskamux', '!', 'filesink', f'location=/out/{self.name}.mkv'], check=True)


def lamp():
    sh('gsettings set org.gnome.desktop.interface color-scheme prefer-dark')
    run('gnome-text-editor', str(HOME / 'Documents/lake.txt'))
    place('texteditor', 1010, 150, 700, 560)
    run('nautilus', '--new-window', str(HOME))
    place('nautilus', 300, 210, 1000, 640)
    time.sleep(5)
    tidy()
    point(820, 620)
    film = Stills('lamp')
    film.hold(0.7)
    x, y, *_ = frame('nautilus')
    film.path(x + 46, y + 22, 0.7)
    film.effect(0.75)
    print('minimized:', ev(f'{WIN % "nautilus"}.minimized'))
    film.hold(0.5)
    film.path(*dock_icon('nautilus'), 0.6)
    film.effect(0.75)
    print('minimized:', ev(f'{WIN % "nautilus"}.minimized'))
    film.hold(0.3)
    film.path(820, 620, 0.7)
    film.hold(0.9)
    film.save()


def style():
    sh('gsettings set org.gnome.desktop.interface color-scheme default')
    run('nautilus', '--new-window', str(HOME))
    place('nautilus', 150, 330, 960, 600)
    run('gnome-control-center', 'background')
    place('settings', 760, 100, 1000, 780)
    time.sleep(8)
    tidy()
    point(1500, 760)
    film = Stills('style')
    film.hold(0.8)
    x, y, width, _ = frame('settings')
    for part in 0.74, 0.52, 0.74:
        film.path(x + width * part, y + 190, 0.6)
        film.effect(0.85)
        print('style:', sh('gsettings get org.gnome.desktop.interface color-scheme'))
        film.hold(0.7)
    film.save()


def desktop():
    sh('gsettings set org.gnome.desktop.interface color-scheme default')
    time.sleep(8)
    tidy()
    point(960, 560)
    with Record('desktop') as r:
        w(0.8)
        r.mark('dock')
        move(620, 1045, 0.8)
        move(1300, 1045, 1.6)
        w(0.2)
        r.mark('menu')
        logo = centre('Main.panel.statusArea.KiwiMenuButton')
        if logo:
            click(*logo, dur=0.8)
            move(logo[0] + 90, 130, 0.8)
            w(0.5)
            chord('esc')
        r.mark('quick')
        quick = centre('Main.panel.statusArea.quickSettings')
        click(*quick)
        w(0.8)
        dark = labelled('Dark Style') or labelled('Dark Mode')
        r.mark('dark')
        if dark:
            click(*dark)
        else:
            sh('gsettings set org.gnome.desktop.interface color-scheme prefer-dark')
        w(2.2)
        tidy()
        chord('esc')
        move(960, 620, 0.6)
        w(1)


def notes():
    sh('pkill -x bonpland-notes; rm -rf ~/.local/share/bonpland-notes')
    run('/usr/local/share/bonpland-notes/bonpland-notes')
    place('notes', 460, 150, 1000, 700)
    time.sleep(15)
    closeall()
    with Record('notes') as r:
        icon = dock_icon('notes')
        r.mark('open')
        if icon:
            click(*icon, dur=0.7)
        else:
            run('/usr/local/share/bonpland-notes/bonpland-notes')
        place('notes', 460, 150, 1000, 700)
        move(1180, 640, 0.6)
        w(1.2)
        r.mark('type')
        chord('ctrl+t')
        type_('Golden Gate\nOne line, and the desktop feels new.\nNotes keeps every tab, even unsaved.', 22)
        w(0.6)
        r.mark('tab')
        chord('ctrl+t')
        w(0.4)
        type_('Friday\n- Publish bonpland\n- Coffee by the bay', 20)
        w(0.8)
        chord('ctrl+shift+tab')
        w(0.9)
        r.mark('close')
        chord('alt+f4')
        w(1.2)
        r.mark('reopen')
        if icon:
            click(*(dock_icon('notes') or icon))
        else:
            run('/usr/local/share/bonpland-notes/bonpland-notes')
        place('notes', 460, 150, 1000, 700)
        w(2.5)


def traffic_light(picture, x, y):
    from gi.repository import GdkPixbuf
    p = GdkPixbuf.Pixbuf.new_from_file(picture)
    data, step, row = p.get_pixels(), p.get_n_channels(), p.get_rowstride()
    return sum(data[i] > 220 and data[i + 1] < 120 and data[i + 2] < 120
               for b in range(y * SCALE, (y + 40) * SCALE) for a in range(x * SCALE, (x + 50) * SCALE)
               for i in (b * row + a * step,)) > 60


LAUNCH = "import sys; from gi.repository import GioUnix; GioUnix.DesktopAppInfo.new_from_filename(sys.argv[1]).launch([], None)"  # there is no gtk-launch here


def chrome():
    # The first run, which reads what bonpland sets for new profiles, also opens a dialog: skipped, so the profile gets it here.
    (HOME / '.config/google-chrome/Default').mkdir(parents=True, exist_ok=True)
    (HOME / '.config/google-chrome/Default/Preferences').write_text(Path('/opt/google/chrome/initial_preferences').read_text())
    (HOME / '.config/google-chrome/First Run').touch()
    (HOME / '.config/google-chrome/Local State').write_text('{"browser": {"last_whats_new_version": 9999}}')  # no news tab on camera
    sh('gsettings set org.gnome.desktop.interface color-scheme default')  # light, as before: the film and its page want it
    launcher = HOME / '.local/share/applications/google-chrome.desktop'
    plain = launcher.read_text()
    # Off camera, and as the dock starts it: the film needs the buttons on the left, which Chrome only gets from GTK.
    for flags in ('', ' --ozone-platform=wayland', ' --ozone-platform=wayland --gtk-version=3'):
        launcher.write_text(plain.replace('google-chrome-stable', 'google-chrome-stable' + flags))
        time.sleep(3)  # the shell reads the launcher again
        run('python3', '-c', LAUNCH, str(launcher))
        place('chrome', 260, 100, 1400, 840, 120)
        time.sleep(20)
        shot('chrome-check')
        left = traffic_light('/out/chrome-check.png', 260, 100)
        print('chrome with', repr(flags), 'has its buttons on the left:', left)
        closeall()
        time.sleep(5)
        if left:
            break
    else:
        raise RuntimeError('Chrome keeps its buttons on the right')
    with Record('chrome') as r:
        icon = dock_icon('chrome')
        r.mark('open')
        if icon:
            click(*icon, dur=0.7)
            time.sleep(12)
        if not ev(f'!!({WIN % "chrome"})'):  # the dock did not start it
            run('python3', '-c', LAUNCH, str(launcher))
        place('chrome', 260, 100, 1400, 840, 120)
        w(1.5)
        r.mark('tab')
        chord('ctrl+t')
        w(0.8)
        type_('github.com/eyverop/bonpland', 18)
        w(0.4)
        chord('enter')
        time.sleep(6)
        w(0.8)
        r.mark('page')
        move(960, 620, 0.6)
        for _ in range(14):
            ev('global.P.notify_scroll_continuous(GLib.get_monotonic_time(), 0, 28, C.ScrollSource.FINGER, 0)')
            w(0.08)
        w(1.5)


def windows():
    sh('gsettings set org.gnome.desktop.interface color-scheme prefer-dark')
    run('nautilus', '--new-window', str(HOME))
    place('nautilus', 200, 130, 1000, 650)
    term = terminal()
    ev(f'{WIN % term}.move_resize_frame(true, 880, 330, 820, 500)')
    run('gnome-text-editor', str(HOME / 'Documents/lake.txt'))
    place('texteditor', 700, 90, 700, 520)
    time.sleep(5)
    tidy()
    with Record('windows') as r:
        w(0.6)
        r.mark('mission')
        chord('super+tab')
        w(1.4)
        files = centre(f"global.get_window_actors().find(a => a.meta_window === {WIN % 'nautilus'})")
        move(520, 520, 0.7)
        w(0.4)
        click()
        ev('Main.overview.visible && Main.overview.hide()')
        w(0.9)
        ev(f'{WIN % "nautilus"}.activate(global.get_current_time())')
        w(0.8)
        x, y, width, height = frame('nautilus')
        r.mark('lamp')
        move(x + 46, y + 22, 0.7)
        click()
        w(0.3)
        if not ev(f'{WIN % "nautilus"}.minimized'):
            ev(f'{WIN % "nautilus"}.minimize()')
        w(1.6)
        r.mark('restore')
        icon = dock_icon('nautilus')
        if icon:
            click(*icon)
        w(1.4)
        if ev(f'{WIN % "nautilus"}.minimized'):
            print('the dock did not restore Files')
            ev(f'{WIN % "nautilus"}.activate(global.get_current_time())')
            w(1)
        r.mark('layouts')
        chord('super+z')
        w(1)
        if not ev('!!global.stage.get_grab_actor()'):
            print('Super+Z opened nothing')
        shot('layouts')
        move(at[0] + 40, at[1] + 40, 0.5)
        w(0.6)
        move(at[0] + 60, at[1], 0.5)
        click()
        w(1.5)
        chord('esc')


def snip():
    run('nautilus', '--new-window', str(HOME / 'Pictures'))
    place('nautilus', 380, 180, 1160, 700)
    time.sleep(4)
    point(1400, 900)
    with Record('snip') as r:
        w(0.6)
        r.mark('bar')
        chord('super+shift+s')
        w(1.6)
        move(560, 360, 0.7)
        r.mark('drag')
        button(True)
        w(0.2)
        move(1260, 760, 1.2)
        button(False)
        w(2)
        chord('esc')
        w(0.6)


def settings():  # framed as the Appearance picture of the 512pixels gallery: the window over the desktop, right of centre
    sh('gsettings set org.gnome.desktop.interface color-scheme default')
    time.sleep(3)
    run('gnome-control-center', 'background')
    place('settings', 570, 90, 1000, 820)
    time.sleep(8)
    tidy()
    point(1600, 960)
    with Record('settings') as r:
        w(1)
        x, y, width, height = frame('settings')
        r.mark('dark')
        click(x + width * 0.74, y + 190, dur=0.9)
        w(1.8)
        print('style after the click:', sh('gsettings get org.gnome.desktop.interface color-scheme'))
        if 'dark' not in sh('gsettings get org.gnome.desktop.interface color-scheme'):
            sh('gsettings set org.gnome.desktop.interface color-scheme prefer-dark')
            w(1.8)
        r.mark('light')
        click(x + width * 0.52, y + 190)
        w(1.6)
        if 'dark' in sh('gsettings get org.gnome.desktop.interface color-scheme'):
            print('the light picture did not take the click')
            sh('gsettings set org.gnome.desktop.interface color-scheme default')
        w(0.6)


def monitor():  # as the Activity Monitor picture: the window alone, large and centred
    sh('gsettings set org.gnome.desktop.interface color-scheme default')
    run('gnome-system-monitor', '-p')
    place('monitor', 390, 90, 1140, 900)
    time.sleep(8)
    tidy()
    point(1500, 900)
    with Record('monitor', apart=True) as r:
        w(0.8)
        r.mark('processes')
        move(1660, 620, 1.2)  # beside the window: over the list it opens tooltips; no graphs, the recording itself fills the processor
        w(4.2)


def tree(node, depth=0):
    if node is None or depth > 40:
        return
    yield node
    for i in range(min(node.get_child_count(), 200)):
        yield from tree(node.get_child_at_index(i), depth + 1)


def widget(app, name, action=False, roles=None):  # by accessibility: (node, x, y) on the screen
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi
    root = Atspi.get_desktop(0)
    for i in range(root.get_child_count()):
        a = root.get_child_at_index(i)
        if not a or app not in (a.get_name() or '').lower():
            continue
        for node in tree(a):
            try:
                if node.get_name() != name or not node.get_state_set().contains(Atspi.StateType.SHOWING) or action and node.get_n_actions() < 1 or roles and node.get_role_name() not in roles:
                    continue
                box = node.get_extents(Atspi.CoordType.WINDOW)
            except GLib.Error:
                continue
            left, top = ev('(() => { const r = global.display.focus_window.get_frame_rect(); return [r.x, r.y]; })()')
            print(name, 'at', box.x, box.y, box.width, box.height)
            return node, left + box.x + box.width / 2, top + box.y + box.height / 2
    print('no widget', app, name)


def press(app, name, dur=0.7):
    found = widget(app, name, True)
    if not found:
        return
    node, x, y = found
    move(x, y, dur)
    w(0.12)
    node.do_action(0)
    w(0.3)


def flip(app, name, dur=0.7):  # a row with a switch: the real pointer, over the switch
    found = widget(app, name, roles=('switch', 'toggle button', 'check box', 'list item'))
    if not found:
        raise RuntimeError(name)
    node, x, y = found
    from gi.repository import Atspi
    click(x + node.get_extents(Atspi.CoordType.WINDOW).width / 2 - 32, y, dur)
    w(0.3)


def glass():
    sh('gsettings set org.gnome.desktop.interface color-scheme default; gsettings set org.gnome.desktop.interface toolkit-accessibility true')
    time.sleep(3)
    run('gnome-control-center', 'background')
    place('settings', 460, 60, 1000, 880)
    time.sleep(10)
    place('settings', 460, 60, 1000, 880)  # it takes no size until it has drawn
    time.sleep(2)
    tidy()
    point(1600, 900)
    with Record('glass') as r:
        w(0.8)
        r.mark('off')
        flip('control-center', 'Liquid Glass')
        w(1.2)
        r.mark('on')
        flip('control-center', 'Liquid Glass')
        w(1.4)
        r.mark('icons')
        press('control-center', 'Tinted')
        w(1.2)
        for colour in 'Purple', 'Green', 'Blue':
            r.mark(colour.lower())
            press('control-center', colour, 0.5)
            w(0.9)
        w(0.8)
        shot('glass-tinted')
        press('control-center', 'Default')
        w(1)
    sh('gsettings set org.gnome.desktop.interface toolkit-accessibility false')


PHOTOS = '/usr/local/share/bonpland-photos/bonpland-photos'


def coffee():  # CC0, by Rachel Michetti, from the samples of scikit-image
    folder = HOME / 'Pictures/Breakfast'
    if not (folder / 'Coffee.jpg').exists():
        folder.mkdir(parents=True, exist_ok=True)
        sh(f'curl -fsSL -o /tmp/coffee.png https://raw.githubusercontent.com/scikit-image/scikit-image/v0.22.0/skimage/data/coffee.png')
        from gi.repository import GdkPixbuf
        p = GdkPixbuf.Pixbuf.new_from_file('/tmp/coffee.png')
        p.scale_simple(p.get_width() * 3, p.get_height() * 3, GdkPixbuf.InterpType.HYPER).savev(str(folder / 'Coffee.jpg'), 'jpeg', ['quality'], ['95'])
    return folder / 'Coffee.jpg'


def edit():
    sh('gsettings set org.gnome.desktop.interface color-scheme default; gsettings set org.gnome.desktop.interface toolkit-accessibility true')
    run('nautilus', '--new-window', str(coffee().parent))
    place('nautilus', 460, 180, 1000, 640)
    time.sleep(8)
    tidy()
    point(1500, 900)
    x, y, *_ = frame('nautilus')
    with Record('edit') as r:
        w(0.6)
        r.mark('menu')
        move(x + 285, y + 135, 0.8)
        button(True, 3)
        time.sleep(0.08)
        button(False, 3)
        w(0.9)
        shot('edit-menu')
        chord('up')
        chord('up')  # the last but one, where extensions go
        shot('edit-chosen')
        r.mark('edit')
        w(0.3)
        chord('enter')
        place('photos', 260, 90, 1400, 860)
        w(2.5)
    sh(f'pkill -f {PHOTOS}; gsettings set org.gnome.desktop.interface toolkit-accessibility false')


class Page:  # the real page, asked where its buttons are; the pointer does the rest
    def __init__(self, path):
        sh(f'sudo install -m 755 {HOME}/src/dist/bonpland-photos-test {PHOTOS}-test')
        self.app = subprocess.Popen([PHOTOS + '-test', str(path)], env={**os.environ, 'BONPLAND_INSIDE': '1'}, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=open(OUT / 'apps.log', 'a'))

    def js(self, code):
        print(json.dumps({'name': 'js', 'value': code}), file=self.app.stdin, flush=True)
        ok, result = json.loads(self.app.stdout.readline())
        if not ok:
            raise RuntimeError(result)
        return result

    def until(self, code, seconds=300):
        end = time.monotonic() + seconds
        while not self.js('return ' + code):
            if time.monotonic() > end:
                raise RuntimeError(code)
            time.sleep(0.3)

    def box(self, find):
        x, y, a, b = self.js(f"const e = {find}; e.scrollIntoView({{block: 'nearest'}}); const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]")
        left, top, *_ = frame('photos')
        return left + x, top + y, a, b

    def click(self, find, dur=0.6):
        x, y, a, b = self.box(find)
        click(x + a / 2, y + b / 2, dur)

    def tab(self, i):
        self.click(f"document.querySelectorAll('[role=tab]')[{i}]")

    def label(self, name, dur=0.6):
        self.click(f"[...document.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') || b.innerText).trim() === {json.dumps(name)})", dur)

    def on(self, u, v):
        x, y, a, b = self.box("document.querySelector('.stage > canvas')")
        return x + a * u, y + b * v


def photos():
    sh('gsettings set org.gnome.desktop.interface color-scheme prefer-dark')
    page = Page(coffee())
    place('photos', 260, 90, 1400, 860)
    page.until("document.querySelector('.stage > canvas')?.dataset.fine === 'true'")
    # The model is downloaded off camera, and used once so that it is awake.
    page.tab(2)
    time.sleep(1)
    corners = [(.545, .72), (.55, .61), (.62, .47), (.655, .16), (.715, .15), (.715, .30), (.665, .50), (.69, .65), (.68, .78), (.62, .84), (.56, .80), (.545, .73)]  # the spoon
    ring = [(a + (c - a) * k / 4, b + (d - b) * k / 4) for (a, b), (c, d) in zip(corners, corners[1:]) for k in range(4)]
    def around(dur):
        move(*page.on(*ring[0]), dur)
        button(True)
        for u, v in ring:
            move(*page.on(u, v), 0.03)
        button(False)
    around(0.3)
    page.until("!!document.querySelector('.dialog')")
    page.label('Download')
    page.until("!document.querySelector('[aria-label=Undo]').disabled")
    time.sleep(2)
    shot('photos-erased')
    page.label('Undo')
    page.tab(0)
    time.sleep(3)
    tidy()
    point(1500, 1000)
    with Record('photos') as r:
        w(0.6)
        r.mark('erase')
        page.tab(2)
        w(0.4)
        around(0.6)
        page.until("!document.querySelector('[aria-label=Undo]').disabled")
        w(1)
        r.mark('enhance')
        page.tab(1)
        w(0.3)
        page.label('Auto enhance')
        w(1.2)
        r.mark('filter')
        page.tab(3)
        w(0.5)
        for name in 'Golden', 'Radiate':
            page.click(f"[...document.querySelectorAll('button')].find(b => b.innerText.trim() === '{name}')", 0.5)
            w(0.9)
        w(0.8)
    page.app.kill()


try:
    install()  # it boots the shell itself
except Exception:
    traceback.print_exc()
if not Path('/tmp/installed').exists():
    sys.exit('the install of this ref did not finish: see progress.png')
lamp_patch()
boot('shell.log')
# Twenty minutes of scenes are worth nothing if the applications do not have the settings of the desktop.
look = sh('''python3 -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk; Gtk.init(); s = Gtk.Settings.get_default(); print(s.props.gtk_decoration_layout, s.props.gtk_font_name)" ''')
print('applications have:', look)
if not look.startswith('close') or 'SF Pro' not in look:
    sys.exit('the applications do not read the settings of the desktop: see portal.log')
for app in (['nautilus', '--new-window', str(HOME)], ['ptyxis', '--new-window']):  # the first start of anything is slow
    run(*app)
time.sleep(30)
closeall()
for s in (desktop, notes, chrome, settings, monitor, windows, snip, glass, edit, photos, lamp, style):
    scene(s)
(OUT / 'journal.log').write_text(sh('journalctl --user --no-pager -n 500 | cut -c1-250'))
shell.terminate()
