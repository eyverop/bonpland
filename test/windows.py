"""windows.py use|restart|style: the clipboard history and the layouts, used with the keyboard and the pointer. "restart" looks at what is left later,
"style" at the corners of a window that draws square ones, and at the change between light and dark."""
import glob, json, os, subprocess, sys, time
import gi
from gi.repository import Gio, GLib

part = sys.argv[1]
if part == 'client':  # two windows of two applications; the entry of the first one is copied from and pasted into
    gi.require_version('Gtk', '4.0')
    from gi.repository import Gdk, GdkPixbuf, Gtk
    title = sys.argv[2]
    GLib.set_prgname(title); Gtk.init()
    window, entry = Gtk.Window(title=title, default_width=500, default_height=320), Gtk.Entry(valign=Gtk.Align.CENTER)
    window.set_child(entry); entry.connect('changed', lambda _: open(f'/tmp/{title}.txt', 'w').write(entry.get_text()))
    def pressed(_, key, *__):
        if key == Gdk.KEY_F5:  # as KeePassXC does
            window.get_clipboard().set_content(Gdk.ContentProvider.new_union([Gdk.ContentProvider.new_for_bytes(kind, GLib.Bytes(data)) for kind, data in (
                ('text/plain;charset=utf-8', b'hunter2'), ('x-kde-passwordManagerHint', b'secret'))]))
        elif key == Gdk.KEY_F6:
            picture = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 320, 200); picture.fill(0xc81e3cff)
            window.get_clipboard().set_content(Gdk.ContentProvider.new_for_bytes('image/png', GLib.Bytes(picture.save_to_bufferv('png', [], [])[1])))
    keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); keys.connect('key-pressed', pressed); window.add_controller(keys)
    if title == 'square':  # as Chrome: red up to its corners, which it does not round
        css = Gtk.CssProvider(); css.load_from_string('window, window * { background: #f00; border-radius: 0; }')
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 900); entry.set_visible(False); window.set_decorated(False)
    if title == 'tabs': entry.set_visible(False); window.add_css_class('chromium'); window.set_titlebar(Gtk.HeaderBar(show_title_buttons=False))  # the names that Chrome looks up in GTK
    window.present(); GLib.MainLoop().run()

bus = Gio.bus_get_sync(Gio.BusType.SESSION)
failed = []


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


def until(what, test, seconds=6):  # test: JavaScript, or a function
    end = time.time() + seconds
    while time.time() < end:
        try:
            value = test() if callable(test) else ev(test)
            if value: return check(what, True) or value
        except (GLib.Error, RuntimeError, OSError): pass
        time.sleep(0.05)
    check(what, False, 'it never happened')


def shot(name): call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, f'/out/windows-{name}.png')))


now = 'imports.gi.GLib.get_monotonic_time()'
def point(x, y): ev(f'global.P.notify_absolute_motion({now}, {x}, {y})'); time.sleep(0.03)
def button(down): ev(f'global.P.notify_button({now}, 1, {down})'); time.sleep(0.05)
def click(x, y): point(x, y); button(1); button(0); time.sleep(0.2)
def hold(value, down): ev(f'global.KB.notify_keyval({now}, {value}, {down})'); time.sleep(0.03)
def key(*values):
    for value in values: hold(value, 1)
    for value in values[::-1]: hold(value, 0)
    time.sleep(0.15)


SUPER, SHIFT, CONTROL, ALT, ESCAPE, ENTER, TAB, LEFT, UP, RIGHT, DOWN = 0xffeb, 0xffe1, 0xffe3, 0xffe9, 0xff1b, 0xff0d, 0xff09, 0xff51, 0xff52, 0xff53, 0xff54
F5, F6 = 0xffc2, 0xffc3
until('GNOME Shell starts', '!Main.layoutManager._startingUp && !!Main.panel.statusArea.clipboardIndicator?._selectionOwnerChangedId', 60); time.sleep(1)
shell = int(subprocess.run(['gnome-shell', '--version'], capture_output=True, text=True).stdout.split()[2].split('.')[0])
ev('Main.overview.hide()'); time.sleep(1)
ev("""const C = imports.gi.Clutter; const seat = (C.get_default_backend ? C.get_default_backend() : global.stage.get_context().get_backend()).get_default_seat();
  global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); global.KB = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE)""")

clip = 'Main.panel.statusArea.clipboardIndicator'
is_open = f'{clip}.menu.isOpen'
def history(): return ev(f"{clip}.clipItemsRadioGroup.map(i => [i.entry?.isImage() ? 'picture' : i.clipContents ?? i.entry.getStringValue(), !!(i.entry ? i.entry.isFavorite() : i.clipFavorite)])")
def texts(): return [text for text, _ in history()]
cache = os.path.expanduser('~/.cache/clipboard-indicator@tudmotu.com')
def on_disk(): return b''.join(open(f, 'rb').read() for f in glob.glob(f'{cache}/*'))
def pictures(folder): return [f for f in glob.glob(folder) if open(f, 'rb').read(4) == b'\x89PNG']
if part == 'restart':
    check('after a restart only what is pinned is left', history() == [['second', True]], history())
    sys.exit(bool(failed))
if part == 'style':
    if shell < 46: print('neither of the two on this GNOME'); sys.exit()
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf
    subprocess.Popen([sys.executable, __file__, 'client', 'square'], env=dict(os.environ, WAYLAND_DISPLAY='wayland-0', GDK_DEBUG='no-portals', GTK_A11Y='none'))
    square = "global.get_window_actors().map(a => a.meta_window).find(w => w.title === 'square')"
    until('the square window opens', f'!!{square}', 40); ev(f'{square}.move_resize_frame(true, 700, 350, 500, 320)'); time.sleep(1)
    def corners(name):  # is each corner red, and the middle of each side
        shot(name); picture = GdkPixbuf.Pixbuf.new_from_file(f'/out/windows-{name}.png'); data, row, size = picture.get_pixels(), picture.get_rowstride(), picture.get_n_channels()
        x, y, w, h = ev(f'(() => {{ const r = {square}.get_frame_rect(); return [r.x, r.y, r.width, r.height]; }})()')
        def red(px, py): r, g, b = data[py * row + px * size:][:3]; return r > 230 and g < 40 and b < 40
        return [red(px, py) for px in (x + 3, x + w - 4) for py in (y + 3, y + h - 4)], [red(x + w // 2, y + 4), red(x + w // 2, y + h - 5), red(x + 4, y + h // 2), red(x + w - 5, y + h // 2)]
    round_, sharp = ([False] * 4, [True] * 4), ([True] * 4, [True] * 4)
    def look(what, name, good): time.sleep(1.2); seen = corners(name); check(what, seen == good, seen)
    look('the four corners of any window are round', 'corners', round_)
    ev(f'(() => {{ const w = {square}; try {{ w.maximize(3); }} catch {{ w.maximize(); }} }})()'); look('also when it fills the screen', 'corners-maximized', round_)
    ev(f'{square}.make_fullscreen()'); look('and square in full screen', 'corners-fullscreen', sharp)
    ev(f'{square}.unmake_fullscreen()'); look('and round again', 'corners-back', round_)

    subprocess.Popen([sys.executable, __file__, 'client', 'tabs'], env=dict(os.environ, WAYLAND_DISPLAY='wayland-0', GDK_DEBUG='no-portals', GTK_A11Y='none'))
    tabs = square.replace('square', 'tabs'); until('a window with the names of Chrome opens', f'!!{tabs}', 40); ev(f'{tabs}.activate(global.get_current_time())'); time.sleep(1.5); shot('tabs')
    x, y, w = ev(f'(() => {{ const r = {tabs}.get_frame_rect(); return [r.x, r.y, r.width]; }})()'); picture = GdkPixbuf.Pixbuf.new_from_file('/out/windows-tabs.png')
    at = (y + 12) * picture.get_rowstride() + (x + w // 3) * picture.get_n_channels(); strip = tuple(picture.get_pixels()[at:at + 3])
    check('the tab strip of Chrome is painted', any(max(abs(a - b) for a, b in zip(strip, c)) < 4 for c in ((0xe7, 0xe8, 0xec), (0x24, 0x25, 0x29))), strip)

    settings, cover = Gio.Settings.new('org.gnome.desktop.interface'), 'Main.layoutManager.screenTransition'
    before = settings.get_string('color-scheme')
    def scheme(value): settings.set_string('color-scheme', value); Gio.Settings.sync()
    def watch():  # the opacity of the old picture until it leaves
        seen, end = [], time.time() + 25
        while time.time() < end:
            visible, opacity, content = ev(f'[{cover}.visible, {cover}.opacity, !!{cover}.content]')
            if not visible: return seen
            check('the old picture is there', False) if not content else seen.append(opacity)
        check('the change ends', False); return seen
    ev('imports.gi.St.Settings.get().enable_animations || imports.gi.St.Settings.get().uninhibit_animations(); imports.gi.St.Settings.get().slow_down_factor = 4')
    print('animations:', ev('imports.gi.St.Settings.get().enable_animations'))
    scheme('default'); time.sleep(5)
    scheme('prefer-dark'); until('any change of style starts from the old picture', f'{cover}.visible && {cover}.opacity > 200')
    seen = watch(); check('and blends', seen == sorted(seen, reverse=True) and sum(20 < o < 235 for o in seen) > 3, seen)
    scheme('default'); until('half way', f'{cover}.visible && {cover}.opacity < 170 && {cover}.opacity > 40', 10)
    scheme('prefer-dark'); time.sleep(0.1); first = ev(f'{cover}.opacity'); seen = watch(); top = seen.index(max(seen)) if seen else 0
    check('changed back half way it returns without a cut', bool(seen) and seen[0] < 235 and max(seen) == 255 and seen[:top] == sorted(seen[:top]) and seen[top:] == sorted(seen[top:], reverse=True), [first, seen])
    ev('imports.gi.St.Settings.get().slow_down_factor = 1'); scheme(before)
    ev("Main.extensionManager.disableExtension('bonpland@eyverop')"); check('without the extension it is the one of GNOME', ev(f"!Object.hasOwn({cover}, 'run')")); ev("Main.extensionManager.enableExtension('bonpland@eyverop')")
    print('failed:', failed or 'nothing'); sys.exit(bool(failed))

check('nothing of Ubuntu moves windows too', ev("Main.extensionManager.lookup('tiling-assistant@ubuntu.com')?.state ?? 0") != 1, ev("Main.extensionManager.lookup('tiling-assistant@ubuntu.com')?.state ?? 'not installed'"))
env = dict(os.environ, WAYLAND_DISPLAY='wayland-0', GDK_DEBUG='no-portals', GTK_A11Y='none')
def window(title): return f"global.get_window_actors().map(a => a.meta_window).find(w => w.title === '{title}')"
for title in 'other', 'editor':
    subprocess.Popen([sys.executable, __file__, 'client', title], env=env)
    until(f'{title} opens', f'!!{window(title)}', 40); time.sleep(1)
editor = window('editor')
def focus(title='editor'): ev(f'{window(title)}.activate(global.get_current_time())'); time.sleep(0.4)
def place(): return ev(f'(() => {{ const r = {editor}.get_frame_rect(); return [r.x, r.y, r.width, r.height]; }})()')
focus()

# The clipboard history.
def entry(): return open('/tmp/editor.txt').read()
def write(text):
    key(CONTROL, ord('a'))
    for letter in text: key(ord(letter))
    until(f'{text} is written', lambda: entry() == text)
for text in 'first', 'second', 'third':
    write(text); key(CONTROL, ord('a')); key(CONTROL, ord('c')); until(f'{text} is in the history', lambda: text in texts())
key(F5); time.sleep(0.6)
hidden = ev(f'{clip}.selection.get_mimetypes(1)')
check('a password is copied but not kept', 'x-kde-passwordManagerHint' in hidden and 'hunter2' not in texts(), texts())
if shell >= 45: key(F6); until('a picture is in the history', lambda: 'picture' in texts())
check('nothing in the disk yet', not any(word in on_disk() for word in (b'first', b'second', b'third', b'PNG')), os.listdir(cache))
write('here')
point(900, 500); key(SUPER, ord('v')); until('Super+V opens the history', is_open); time.sleep(0.6); shot('clipboard')
check('the notifications stay closed', not ev('Main.panel.statusArea.dateMenu.menu.isOpen'))
box = ev(f'(() => {{ const b = {clip}.menu.box; return [...b.get_transformed_position(), ...b.get_transformed_size()]; }})()')
check('it opens where it should', (box[0] - 30 <= 900 <= box[0] + box[2] + 30 and box[1] - 30 <= 500 <= box[1] + box[3] + 30) if shell >= 45 else box[1] < 60, box)
check('no icon in the bar' if shell >= 45 else 'an icon in the bar', ev(f'{clip}.container.visible && {clip}.get_transformed_size()[0] > 2') == (shell < 45), ev(f'{clip}.get_transformed_size()'))
key(ESCAPE); until('Escape closes it', f'!{is_open}')
def middle(actor): return ev(f'(() => {{ const a = {actor}, [x, y] = a.get_transformed_position(), [w, h] = a.get_transformed_size(); return [x + w / 2, y + h / 2]; }})()')
def item(text): return f"{clip}.clipItemsRadioGroup.find(i => (i.entry?.isImage() ? 'picture' : i.clipContents ?? i.entry.getStringValue()) === '{text}')"
def open_history(): key(SUPER, ord('v')); until('the history opens', is_open); time.sleep(0.5)
focus(); key(CONTROL, ord('a')); open_history(); click(*middle(f"{item('first')}.label")); until('choosing closes it', f'!{is_open}'); time.sleep(0.5)
if shell < 45: key(CONTROL, ord('v'))
until('what is chosen is pasted', lambda: entry() == 'first')
key(CONTROL, ord('a')); open_history()
for _ in range(12):  # with the keyboard alone
    if ev(f"global.stage.key_focus === {item('third')}"): break
    key(DOWN)
key(ENTER); time.sleep(0.6)
if shell < 45: key(CONTROL, ord('v'))
until('and with the keyboard', lambda: entry() == 'third')

# Pinning, the disk, and what locking the screen does.
def pin(text): open_history(); click(*middle(f"{item(text)}.icofavBtn")); time.sleep(0.5); shot(f'pinned-{text}'); key(ESCAPE); time.sleep(0.4)
pin('second')
until('only what is pinned is in the disk', lambda: b'second' in on_disk() and not any(word in on_disk() for word in (b'first', b'third', b'PNG', b'hunter2')))
if shell >= 45:
    runtime = GLib.get_user_runtime_dir() + '/clipboard-*'
    check('a picture waits in memory', len(pictures(runtime)) == 1 and not pictures(f'{cache}/*'))
    pin('picture'); until('a pinned picture is in the disk', lambda: len(pictures(f'{cache}/*')) == 1 and not pictures(runtime))
    pin('picture'); until('and it leaves when it is no longer pinned', lambda: not pictures(f'{cache}/*'))
# As when the extensions start again after a lock: it writes an empty history and the whole one in a row, and the last one has to stay.
ev(f'(() => {{ const c = {clip}, all = c.clipItemsRadioGroup; for (let i = 0; i < 20; i++) {{ c.clipItemsRadioGroup = []; c._updateCache(); c.clipItemsRadioGroup = all; c._updateCache(); }} }})()'); time.sleep(1.5)
check('what is pinned stays in the disk after many writes', b'second' in on_disk(), os.listdir(cache))
before = history()
ev("Main.sessionMode.pushMode('unlock-dialog')"); time.sleep(1.5)
check('it stops while the screen is locked', not ev(f'!!{clip}'))
ev("Main.sessionMode.popMode('unlock-dialog')"); until('it is back', f'{clip}?._selectionOwnerChangedId'); time.sleep(4)  # the icons of the desktop start again too, and take the keyboard
check('the history survives locking the screen', sorted(history()) == sorted(before), history())

# The layouts. The work area is the screen without the bar and the dock.
X, Y, W, H = ev(f'(() => {{ const r = {editor}.get_work_area_current_monitor(); return [r.x, r.y, r.width, r.height]; }})()')
def at(what, x, y, w, h, seconds=3):
    want = [X + x * W, Y + y * H, w * W, h * H]
    try: until(what, lambda: all(abs(a - b) <= 3 for a, b in zip(place(), want)), seconds)
    finally:
        if what in failed: print('    ', place(), 'and not', want); shot('failed-' + what.replace(' ', '-').replace('+', '-'))
def reset(): ev(f'(() => {{ const w = {editor}; try {{ w.unmaximize(3); }} catch {{ w.unmaximize(); }} w.move_resize_frame(true, 700, 350, 500, 320); }})()'); focus(); time.sleep(0.5)
ev("""global.menu = () => { const all = []; const walk = a => { if (a._delegate?.isOpen && a.has_style_class_name?.('popup-menu') && a.mapped) all.push(a._delegate); a.get_children().forEach(walk); }; walk(Main.uiGroup); return all.at ? all.at(-1) : all[all.length - 1]; };
  global.tiles = () => { const all = []; const walk = a => { if (a._btn && a.tile && a.mapped) all.push(a); a.get_children().forEach(walk); }; walk(global.menu().actor); return all; }""")
reset()
key(ALT, ord(' ')); until('Alt+Space still opens the menu of the window', '!!global.menu()'); time.sleep(0.4); key(ESCAPE); time.sleep(0.4)
key(SUPER, ord('z')); until('Super+Z opens the menu of the window', '!!global.menu()'); time.sleep(0.6); shot('layouts')
count = ev('global.tiles().length'); check('with the six layouts', count == 2 + 2 + 3 + 3 + 4 + 3, count)
def tile(x, w, h=1): return f'global.tiles().find(t => Math.abs(t.tile.x - {x}) < .01 && Math.abs(t.tile.width - {w}) < .01 && t.tile.height === {h})'
click(*middle(tile(1 / 3, 1 / 3))); at('the middle third', 1 / 3, 0, 1 / 3, 1); shot('third')
key(SUPER, ord('z')); time.sleep(0.6)
def reached(): return ev('(() => { const t = global.tiles().find(t => t._btn.has_key_focus())?.tile; return t ? [t.x, t.y, t.width, t.height] : null; })()')
for _ in range(20):
    if reached(): break
    key(DOWN)
first = reached(); key(LEFT); key(LEFT); chosen = reached(); shot('layouts-keyboard')
check('the keyboard moves between the layouts', first and chosen and first != chosen, f'{first} {chosen}')
key(ENTER); at('and chooses one', *chosen); until('and the menu closes', '!global.menu()')


def drag(x, y):  # the window by its title, and what shows before letting go
    reset(); left, top, *_ = place(); start = (left + 200, top + 20)
    point(*start); button(1)
    for step in range(1, 13): point(start[0] + (x - start[0]) * step / 12, start[1] + (y - start[1]) * step / 12)
    point(x, y); time.sleep(0.5); shot(f'drag-{x}-{y}'); button(0); time.sleep(0.6)
drag(0, 540); at('dragged to the left', 0, 0, .5, 1)
drag(1919, 540); at('dragged to the right', .5, 0, .5, 1)
drag(1, Y + 1); at('dragged to a corner', 0, 0, .5, .5)
drag(1918, 1078); at('dragged to the other corner', .5, .5, .5, .5)
drag(700, 0); at('dragged to the top', 0, 0, 1, 1)
drag(960, 1079); time.sleep(0.3); check('dragged to the bottom, it stays as it was', place()[2:] == [500, 320], place())
drag(700, 0)
full = 'is_maximized' if ev(f'!!{editor}.is_maximized') else 'get_maximized'
check('which maximizes', bool(ev(f'{editor}.{full}()')))

reset(); key(SUPER, LEFT); at('Super+Left', 0, 0, .5, 1)
key(SUPER, RIGHT); at('Super+Right', .5, 0, .5, 1)
key(SUPER, UP); at('Super+Up', 0, 0, 1, 1); check('Super+Up maximizes', bool(ev(f'{editor}.{full}()')))
key(SUPER, DOWN); time.sleep(0.5); check('Super+Down leaves it as it was', not ev(f'{editor}.{full}()') and place()[2] < W * .9, place())

# What was there before.
reset(); carousel = "!global.window_group.visible || Main.uiGroup.get_children().some(a => a.name === 'coverflow-alt-tab-background-group' && a.mapped)"
interface = Gio.Settings.new('org.gnome.desktop.interface'); before = interface.get_string('color-scheme')
for scheme, target in ('prefer-dark', 'other'), ('default', 'editor'):
    interface.set_string('color-scheme', scheme); Gio.Settings.sync(); time.sleep(5)
    if scheme == 'default': ev('imports.gi.St.Settings.get().enable_animations || imports.gi.St.Settings.get().uninhibit_animations()')  # first without them, as in a virtual machine
    hold(ALT, 1); key(TAB); until('Alt+Tab opens the carousel', carousel); time.sleep(0.6); shot(f'alt-tab-{scheme}')
    check('and the bar stays', ev('Main.layoutManager.panelBox.opacity') == 255)
    hold(ALT, 0); until('letting go goes to the other window', f"global.display.focus_window?.title === '{target}'")
    until('and it closes', f'!({carousel}) && global.window_group.visible')
hold(ALT, 1); key(TAB); key(TAB); hold(ALT, 0); until('all the way round it stays in the same one', f"!({carousel}) && global.display.focus_window?.title === 'editor'")
hold(ALT, 1); hold(TAB, 1); hold(ALT, 0); hold(TAB, 0); until('a quick Alt+Tab, without the carousel, goes to the other one', "global.display.focus_window?.title === 'other'")
interface.set_string('color-scheme', before); Gio.Settings.sync()
errors = [line for line in open('/out/windows-use.log', errors='replace') if 'CoverflowAltTab@' in line]
check('without errors', not errors, errors[:5])
settings = lambda schema, name: Gio.Settings.new(schema).get_value(name).print_(False)
check('the buttons are on the left', settings('org.gnome.desktop.wm.preferences', 'button-layout') == "'close,minimize,maximize:'")
check('GNOME does not move windows too', settings('org.gnome.mutter', 'edge-tiling') == 'false')
ev("Main.extensionManager.disableExtension('tilingshell@ferrarodomenico.com')")
until('and does it again without the extension', lambda: subprocess.run(['gsettings', 'get', 'org.gnome.desktop.wm.keybindings', 'maximize'], capture_output=True, text=True).stdout.strip() == "['<Super>Up']")
ev("Main.extensionManager.enableExtension('tilingshell@ferrarodomenico.com')"); time.sleep(0.5)
print('failed:', failed or 'nothing'); sys.exit(bool(failed))
