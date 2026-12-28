"""Photos in a real GNOME Shell, with the pointer and the keyboard, looking at the pixels of the files that it writes.
files: from the menu of Files. tools: each tool. models: what downloads a model, and how long it takes."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, Gio, GLib

APP = '/usr/local/share/bonpland-photos/bonpland-photos'
DATA = Path.home() / '.local/share/bonpland-photos'
WINDOW = "global.get_window_actors().find(a => /eyver.bonpland.Photos/i.test((a.meta_window.get_wm_class() ?? '') + a.meta_window.get_gtk_application_id()))"
os.environ['WAYLAND_DISPLAY'] = 'wayland-0'
os.environ.pop('DISPLAY', None)
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
failed = []
vm = os.getenv('BONPLAND_VM') == '1'


def astronaut():
    # NASA, public domain, distributed by scikit-image.
    return subprocess.run(['curl', '-fsSL', '--retry', '5', '--retry-all-errors', 'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.22.0/skimage/data/astronaut.png'], stdout=subprocess.PIPE, check=True).stdout


def call(path, method, args):
    interface, _, member = method.rpartition('.')
    return bus.call_sync('org.gnome.Shell', path, interface, member, args, None, Gio.DBusCallFlags.NONE, 20000, None).unpack()


def ev(code):
    ok, value = call('/org/gnome/Shell', 'org.gnome.Shell.Eval', GLib.Variant('(s)', (code,)))
    if not ok: raise RuntimeError(f'{value}: {code[:200]}')
    return json.loads(value) if value else None


def check(what, good, detail=''):
    print('ok  ' if good else 'FAIL', what, detail, flush=True)
    if not good: failed.append(what)


def until(what, test, seconds=20):
    end, value = time.time() + seconds, None
    while time.time() < end:
        try:
            value = test()
            if value: return check(what, True) or value
        except (GLib.Error, RuntimeError, TypeError, OSError) as error: value = error
        time.sleep(0.05)
    check(what, False, repr(value)); shot('failed-' + what.replace(' ', '-')[:40])


def shot(name):
    time.sleep(0.4)
    if vm:
        flag = Path('/tmp/captured')
        flag.unlink(missing_ok=True)
        print(f"SCREEN:{os.environ['PHOTO_SCHEME']}-{name}", flush=True)
        for _ in range(200):
            if flag.exists(): return
            time.sleep(0.1)
        raise TimeoutError(name)
    call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, f'/out/photos-{name}.png')))


CONTROL, SHIFT = 0xffe3, 0xffe1
ENTER, ESCAPE, END, UP, F10 = 0xff0d, 0xff1b, 0xff57, 0xff52, 0xffc7
now = 'imports.gi.GLib.get_monotonic_time()'
def key(*values):
    ev('; '.join(f'global.KB.notify_keyval({now}, {value if isinstance(value, int) else ord(value)}, {down})' for down, order in ((1, values), (0, values[::-1])) for value in order)); time.sleep(0.05)
def write(text):
    for letter in text: key(letter)
def move(x, y): ev(f'global.P.notify_absolute_motion({now}, {x}, {y})'); time.sleep(0.03)
def button(down, which=1): ev(f'global.P.notify_button({now}, {which}, {int(down)})'); time.sleep(0.05)
def windows(): return ev(f'!!{WINDOW}')


def paint(path, shapes=(), back=0x4060a0ff):
    pixels = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1200, 800); pixels.fill(back)
    for x, y, w, h, color in shapes: pixels.new_subpixbuf(x, y, w, h).fill(color)
    pixels.savev(str(path), 'png', [], [])


def look(path):
    """Its size and a function that reads a pixel."""
    p = GdkPixbuf.Pixbuf.new_from_file(str(path)); data, row, step = p.get_pixels(), p.get_rowstride(), p.get_n_channels()
    return (p.get_width(), p.get_height()), lambda x, y: tuple(data[y * row + x * step:y * row + x * step + step])


def files():
    """Edit in the menu of Files, only for pictures."""
    subprocess.run(['gsettings', 'set', 'org.gnome.desktop.interface', 'toolkit-accessibility', 'true']) # now: GNOME 42 breaks if it starts with it
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi
    folder = Path('/tmp/pictures'); shutil.rmtree(folder, ignore_errors=True); folder.mkdir()
    paint(folder / 'a b.png', [(100, 100, 400, 300, 0xffe9b0ff)])
    if vm: (folder / 'a b.png').write_bytes(astronaut())
    (folder / 'text.txt').write_text('x')

    def tree(node):
        if node is None: return
        yield node
        for i in range(node.get_child_count()): yield from tree(node.get_child_at_index(i))
    def seen():
        desktop = Atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            application = desktop.get_child_at_index(i)
            if application and 'nautilus' in (application.get_name() or '').lower(): yield from (n for n in tree(application) if n.get_state_set().contains(Atspi.StateType.SHOWING))

    # GTK 4 does not tell accessibility what its menus have: there, the keyboard chooses the last but one, where extensions go.
    old = ' 42.' in subprocess.run(['gnome-shell', '--version'], capture_output=True, text=True).stdout

    def wheel():
        files = lambda: ev("/nautilus/i.test(global.display.focus_window?.get_wm_class() ?? '')")
        # First the double click: it tells how long a file takes to open here, so the wheel gets more than that.
        start = time.time()
        for _ in range(2): button(True); button(False)
        until('a double click opens the file', lambda: ev('!!global.display.focus_window') and not files(), 60)
        took = time.time() - start; print(f'     in {took:.1f} s')
        time.sleep(1); ev('global.display.focus_window.delete(global.get_current_time())')
        until('and it closes', files)
        time.sleep(1); button(True, 2); button(False, 2); time.sleep(took + 5)
        check('the wheel does not open the file under it', files())

    def menu(name):
        subprocess.Popen(['nautilus', '--select', str(folder / name)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        until(f'Files shows {name}', lambda: ev("!!global.display.focus_window && /nautilus/i.test(global.display.focus_window.get_wm_class() ?? '')")); time.sleep(3)
        boxes = [node.get_extents(Atspi.CoordType.WINDOW) for node in seen() if node.get_name() == name]
        box = next((b for b in boxes if b.width > 0 and b.height > 0), None); print('    ', name, 'is at', [(b.x, b.y, b.width, b.height) for b in boxes])
        if box:
            left, top = ev('(() => { const r = global.display.focus_window.get_frame_rect(); return [r.x, r.y]; })()')
            move(left + box.x + box.width / 2, top + box.y + box.height / 2)
            if vm and name == 'text.txt': wheel()
            button(True, 3); button(False, 3)
        elif not old: key(SHIFT, F10) # 26.10 does not tell where the icons are
        time.sleep(1.5); shot('files-' + name.replace(' ', '-'))
        if not old: key(UP); key(UP); time.sleep(0.3); shot('files-chosen-' + name.replace(' ', '-')); return key(ENTER)
        return {node.get_name(): node for node in seen() if node.get_role() in (Atspi.Role.MENU_ITEM, Atspi.Role.PUSH_BUTTON)}
    text = menu('text.txt')
    if old: check('nothing to edit in a text', 'Edit' not in text and 'Properties' in ' '.join(filter(None, text)), sorted(filter(None, text)))
    else: time.sleep(4); check('nothing to edit in a text', not windows())
    key(ESCAPE); subprocess.run(['nautilus', '-q'], stderr=subprocess.DEVNULL); time.sleep(1)
    picture = menu('a b.png')
    if old:
        if 'Edit' not in picture: return check('a picture can be edited', False, sorted(filter(None, picture)))
        picture['Edit'].do_action(0)
    until('a picture can be edited', windows)
    viewer = subprocess.run(['gio', 'mime', 'image/png'], env={**os.environ, 'XDG_CURRENT_DESKTOP': 'GNOME' if vm else 'ubuntu:GNOME', 'LANG': 'C.UTF-8'}, capture_output=True, text=True).stdout.splitlines()[0]
    check('pictures still open where they did', 'bonpland' not in viewer, viewer)
    until('and it opens in Photos', lambda: ev(f'{WINDOW}.meta_window.get_title()') == 'a b.png'); time.sleep(2); shot('files-opened')
    subprocess.run(['pkill', '-f', APP]); subprocess.run(['nautilus', '-q'], stderr=subprocess.DEVNULL)
    until('it is closed', lambda: not windows())


class Page:
    def __init__(self, path, language, scheme):
        os.environ['LANG'] = os.environ['LANGUAGE'] = language
        subprocess.run(['gsettings', 'set', 'org.gnome.desktop.interface', 'color-scheme', scheme])
        begin = time.monotonic()
        self.app = subprocess.Popen([APP + '-test', str(path)], env={**os.environ, 'BONPLAND_INSIDE': '1'}, text=True, encoding='utf-8', stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        until('the window opens', windows); seen = time.monotonic() - begin
        until('the picture is drawn', lambda: self.fine())
        self.js('await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))') # and on the screen
        print(f'     window in {seen:.2f} s, picture in {time.monotonic() - begin:.2f} s', flush=True)
        ev(f'{WINDOW}.meta_window.activate(global.get_current_time())'); time.sleep(0.8)

    def command(self, name, value=None):
        print(json.dumps(dict(name=name, value=value)), file=self.app.stdin, flush=True)
        ok, result = json.loads(self.app.stdout.readline())
        if not ok: raise RuntimeError(result)
        return result

    def js(self, code): return self.command('js', code)
    def fine(self): return self.js("return document.querySelector('.stage > canvas')?.dataset.fine === 'true'")
    def settle(self): time.sleep(0.5); until('it is drawn again', self.fine)

    def point(self, find):
        """The middle of an element, on the screen."""
        x, y = self.js(f"const e = {find}; e.scrollIntoView({{block: 'nearest'}}); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]")
        left, top = ev(f'(() => {{ const r = {WINDOW}.meta_window.get_frame_rect(); return [r.x, r.y]; }})()')
        return left + x, top + y

    def on(self, u, v):
        """A point of the picture, from 0 to 1."""
        x, y, w, h = self.js("const r = document.querySelector('.stage > canvas').getBoundingClientRect(); return [r.x, r.y, r.width, r.height]")
        left, top = ev(f'(() => {{ const r = {WINDOW}.meta_window.get_frame_rect(); return [r.x, r.y]; }})()')
        return left + x + u * w, top + y + v * h

    def drag(self, *points):
        move(*points[0]); button(True)
        for a, b in zip(points, points[1:]):
            for i in range(1, 9): move(a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8)
        button(False); time.sleep(0.2)

    def click(self, find): self.drag(self.point(find)); time.sleep(0.25)
    def tab(self, i): self.click(f"document.querySelectorAll('[role=tab]')[{i}]"); time.sleep(0.5); self.settle()
    def label(self, *names): self.click(f"[...document.querySelectorAll('button')].find(b => {json.dumps(names)}.includes((b.getAttribute('aria-label') || b.innerText).trim()))")
    def slide(self, *names):
        self.js(f"[...document.querySelectorAll('.slider')].find(s => {json.dumps(names)}.includes(s.querySelector('span span').innerText)).querySelector('input').focus()"); key(END)

    def save(self, path):
        before = path.stat().st_mtime_ns
        key(CONTROL, 's'); until('it is saved', lambda: path.stat().st_mtime_ns != before); time.sleep(0.4); self.settle()

    def end(self):
        if self.app.poll() is None: self.command('close')
        code = self.app.wait(timeout=15); check('it ends', code == 0, code); until('and its window goes', lambda: not windows(), 3) # GNOME Shell takes it away a moment after


def tools(language, scheme):
    shutil.rmtree(DATA, ignore_errors=True)
    name, path = language[:2], Path('/tmp/a picture.png')
    paint(path, [(0, 0, 600, 800, 0xc05040ff), (500, 300, 200, 200, 0xf0f0f0ff)])
    first = path.read_bytes()
    page = Page(path, language, scheme)
    shot(f'{name}-crop')
    check('the window buttons do not cover the page', page.js("return document.querySelector('.top .icon-button').getBoundingClientRect().left") >= page.command('state')['insets']['left'])
    check('nothing sticks out', page.js("return [...document.querySelectorAll('button, .slider, footer, h3')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.right > innerWidth + 1 || r.left < -1 || e.scrollWidth > e.clientWidth + 2); }).map(e => e.innerText || e.getAttribute('aria-label'))") == [])

    if name != 'en': return page.end()  # the other language only has to fit
    page.js("globalThis.__seen = []; for (const type of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture']) addEventListener(type, (e) => __seen.push([type, e.target.className, Math.round(e.clientX), Math.round(e.clientY)].join(' ')), true)")
    corner = page.point("document.querySelector('.grip.se')")
    until('the page feels the pointer', lambda: (move(corner[0] - 2, corner[1]), move(*corner), page.js("return __seen.some((e) => e.startsWith('pointermove grip'))"))[-1])
    page.drag(corner, page.on(0.5, 0.5)); shot(f'{name}-cropped'); page.save(path); print('    ', page.js('return __seen'))
    size, at = look(path); check('the corner crops', abs(size[0] - 600) < 6 and abs(size[1] - 400) < 6 and at(20, 20) == (0xc0, 0x50, 0x40), [size, at(20, 20)])
    page.label('Revert', 'Volver al original'); page.settle(); page.save(path)
    check('the original comes back, byte by byte', path.read_bytes() == first)

    page.label('Rotate right', 'Girar a la derecha'); page.settle(); key(CONTROL, 'z'); page.settle(); key(CONTROL, SHIFT, 'z'); page.settle(); page.save(path)
    size, at = look(path); check('it turns, after undoing and redoing', size == (800, 1200) and at(400, 100)[0] > 150 and at(400, 1100)[2] > 150, [size, at(400, 100), at(400, 1100)])
    page.label('Revert', 'Volver al original'); page.settle(); page.save(path)

    page.tab(1); page.slide('Brightness', 'Brillo'); page.settle(); shot(f'{name}-enhance'); page.save(path)
    check('it gets brighter', sum(look(path)[1](1100, 700)) > 0x40 + 0x60 + 0xa0 + 60, look(path)[1](1100, 700))
    page.label('Revert', 'Volver al original'); page.settle(); page.save(path)

    page.tab(3); time.sleep(1); shot(f'{name}-stylize'); page.label('More', 'Más'); page.label('Mono'); page.settle(); shot(f'{name}-filters'); page.save(path)
    r, g, b = look(path)[1](1100, 700)[:3]; check('a filter without colour', max(r, g, b) - min(r, g, b) < 4, (r, g, b))
    page.label('Revert', 'Volver al original'); page.settle(); page.save(path)

    page.label('Draw', 'Dibujar'); page.drag(page.on(0.7, 0.8), page.on(0.95, 0.8)); page.settle(); shot(f'{name}-draw'); page.save(path)
    check('the pen writes', look(path)[1](1000, 640) [:3] == (255, 59, 48), look(path)[1](1000, 640))
    page.label('Revert', 'Volver al original'); page.settle(); page.save(path)
    check('and nothing is left of all that', path.read_bytes() == first)

    page.tab(2); move(*page.on(0.5, 0.5)); shot(f'{name}-repair'); page.drag(page.on(0.45, 0.45), page.on(0.55, 0.55))
    until('it asks before it downloads', lambda: page.js("return !!document.querySelector('.dialog')")); shot(f'{name}-download'); key(ESCAPE); time.sleep(0.3)
    check('and it can be refused', page.js("return !document.querySelector('.dialog') && !document.querySelector('.busy')"))

    copy = Path('/tmp/copy.jpg'); copy.unlink(missing_ok=True); page.tab(0)
    page.label('Rotate left', 'Girar a la izquierda'); page.settle()
    main = ev(f'{WINDOW}.meta_window.get_id()'); focused = 'global.display.focus_window?.get_id()'
    key(CONTROL, SHIFT, 's'); until('the file chooser opens', lambda: ev(focused) not in (None, main)); time.sleep(1); key(CONTROL, 'a'); write(str(copy)); time.sleep(0.5); key(ENTER)
    until('a copy in another format', lambda: copy.exists() and look(copy)[0] == (800, 1200)); check('and the file is as it was', path.read_bytes() == first)
    time.sleep(0.5); page.settle()

    page.label('Flip vertically', 'Voltear en vertical'); page.settle(); page.command('close')
    until('it asks before it loses a change', lambda: page.js("return !!document.querySelector('.dialog')")); shot(f'{name}-close'); time.sleep(6); check('and waits', windows()); key(ESCAPE); time.sleep(0.3)
    check('it can stay', windows()); page.command('close'); time.sleep(0.5); before = copy.read_bytes()
    page.label('Don’t Save', 'No guardar'); page.app.wait(timeout=15); page.end(); check('without saving', copy.read_bytes() == before)


def models(language, scheme):
    shutil.rmtree(DATA, ignore_errors=True)
    path = Path('/tmp/person.png') # NASA, public domain
    original = astronaut()
    path.write_bytes(original)
    page = Page(path, language, scheme)
    peak = lambda: int(next(line for line in Path(f'/proc/{page.app.pid}/status').read_text().splitlines() if line.startswith('VmHWM')).split()[1]) // 1024

    def download(what):
        until(f'{what}: it asks', lambda: page.js("return !!document.querySelector('.dialog')")); page.label('Download'); begin = time.time(); time.sleep(1.5); shot(f'downloading-{what}')
        until(f'{what}: it is downloaded', lambda: page.js("return !document.querySelector('.dialog')"), 240); print(f'     {what} downloaded in {time.time() - begin:.1f} s'); return time.time()
    def ready(what, begin):
        time.sleep(0.2); until(f'{what} is done', lambda: page.js("return !document.querySelector('.busy')"), 120); print(f'     {what} in {time.time() - begin:.1f} s, {peak()} MB at most', flush=True); page.settle()

    if vm:
        page.drag(page.point("document.querySelector('.grip.se')"), page.on(0.8, 0.8))
        shot('crop'); page.save(path)
        check('crop saved', all(abs(side - 410) < 6 for side in look(path)[0]), look(path)[0])
        page.label('Revert'); page.settle(); page.save(path)
        check('original restored byte for byte', path.read_bytes() == original)
        page.tab(1); page.label('Auto enhance'); page.settle(); shot('enhance'); page.save(path)
        check('enhanced', path.read_bytes() != original)
        page.label('Revert'); page.settle(); page.save(path)
        page.tab(3); page.label('More'); page.label('Mono'); page.settle(); shot('filter'); page.save(path)
        rgb = look(path)[1](225, 120)[:3]
        check('mono', max(rgb) - min(rgb) < 4, rgb)
        page.label('Revert'); page.settle(); page.save(path)
    page.tab(2)
    if vm: shot('before-erase')
    ring = [page.on(0.72 + 0.07 * dx, 0.14 + 0.09 * dy) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -0.9))]
    sample = (368, 72)
    if vm:
        # Enclose the complete circular mission patch, not just a corner of the shuttle.
        import math
        sample = (170, 386)
        ring = [page.on((170 + 42 * math.cos(i * math.pi / 6)) / 512,
                        (386 + 42 * math.sin(i * math.pi / 6)) / 512) for i in range(13)]
    page.drag(*ring); ready('erase', download('erase')); shot('erased')
    old = look(path); page.save(path); new = look(path)
    check('only what was marked changes', all(old[1](x, y) == new[1](x, y) for x, y in ((20, 20), (250, 250), (500, 500))) and old[1](*sample) != new[1](*sample), [old[1](*sample), new[1](*sample)])
    page.label('Revert'); page.settle(); page.save(path)

    if vm:
        check('original restored after erase', path.read_bytes() == original)
        return page.end()

    page.tab(1); page.label('Background'); time.sleep(0.5); page.label('Remove'); ready('background', download('background')); shot('background-removed'); page.save(path)
    at = look(path)[1]; check('the person stays and the rest is clear', len(at(5, 5)) == 4 and at(20, 250)[3] < 40 and at(225, 120)[3] > 220, [at(20, 250), at(225, 120)])
    page.label('Revert'); page.settle(); page.save(path)
    page.label('Blur'); ready('blur', time.time()); shot('background-blurred')
    page.label('Relight'); time.sleep(0.5); page.label('Add a light'); ready('relight', download('relight')); shot('relight')
    page.label('Revert'); time.sleep(0.5); page.settle(); page.end()


until('GNOME Shell starts', lambda: ev('!Main.layoutManager._startingUp'), 60)
ev("(() => { const C = imports.gi.Clutter, seat = (C.get_default_backend?.() ?? global.stage.context.get_backend()).get_default_seat(); global.KB = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE); global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); Main.overview.hide(); return 1; })()")
key(SHIFT)
try: {'files': files, 'tools': tools, 'models': models}[sys.argv[1]](*sys.argv[2:])
except Exception as error:
    import traceback; traceback.print_exc(); check('every step', False, repr(error)); shot(f'{sys.argv[1]}-stopped'); subprocess.run(['pkill', '-f', APP])
sys.stdout.flush(); os._exit(bool(failed))
