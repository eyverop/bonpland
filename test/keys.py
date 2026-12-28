"""keys.py STUBS: no two actions share a shortcut, and every shortcut of Windows does its job when it is pressed."""
import glob, json, os, re, subprocess, sys, time
from gi.repository import Gio, GLib

stubs, home = sys.argv[1], os.path.expanduser('~')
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
    return good


def until(what, test, seconds=8):  # test: JavaScript, or a function
    end = time.time() + seconds
    while time.time() < end:
        try:
            if test() if callable(test) else ev(test): return check(what, True)
        except (GLib.Error, RuntimeError): pass
        time.sleep(0.1)
    return check(what, False)


SUPER, SHIFT, CONTROL, ALT, ESCAPE, TAB, SPACE, PRINT, F4, LEFT, RIGHT, DOWN, RETURN = 0xffeb, 0xffe1, 0xffe3, 0xffe9, 0xff1b, 0xff09, 0x20, 0xff61, 0xffc1, 0xff51, 0xff53, 0xff54, 0xff0d
def send(values, down):
    for value in values: ev(f'global.KB.notify_keyval(imports.gi.GLib.get_monotonic_time(), {ord(value) if isinstance(value, str) else value}, {down})')
def key(*values): send(values, 1); send(values[::-1], 0); time.sleep(0.3)
def shot(name): call('/org/gnome/Shell/Screenshot', 'org.gnome.Shell.Screenshot.Screenshot', GLib.Variant('(bbs)', (False, False, f'/out/keys-{name}.png')))
def pressed(line): return lambda: line in open(f'{home}/pressed').read()


until('GNOME Shell starts', '!Main.layoutManager._startingUp', 60)
version = int(re.search(r'\d+', subprocess.check_output(['gnome-shell', '--version'], text=True)).group())
enabled = set(Gio.Settings.new('org.gnome.shell').get_strv('enabled-extensions'))

# Who has each shortcut, in the settings that count now.
def keys(text):
    *modifiers, last = re.findall('[^<>]+', re.sub('primary|ctrl', 'control', text.lower())) or ['']
    return frozenset(modifiers), last
def shortcuts():
    owners, source = {}, Gio.SettingsSchemaSource.get_default()
    def add(settings, name):
        for one in settings.props.settings_schema.list_keys():
            value = settings.get_value(one)
            for text in value.unpack() if value.get_type_string() == 'as' else [value.unpack()] if one == 'binding' else []:
                if re.match(r'(<\w+>)+\w', text) or text == 'Print': owners.setdefault(keys(text), []).append(f'{name} {one}')
    for name in 'desktop.wm.keybindings', 'shell.keybindings', 'mutter.keybindings', 'mutter.wayland.keybindings', 'settings-daemon.plugins.media-keys':
        add(Gio.Settings.new(f'org.gnome.{name}'), name)
    for path in Gio.Settings.new('org.gnome.settings-daemon.plugins.media-keys').get_strv('custom-keybindings'):
        add(Gio.Settings.new_with_path('org.gnome.settings-daemon.plugins.media-keys.custom-keybinding', path), path.split('/')[-2])
    for folder in glob.glob(f'{home}/.local/share/gnome-shell/extensions/*/schemas') + glob.glob('/usr/share/gnome-shell/extensions/*/schemas'):
        uuid = folder.split('/')[-2]
        if uuid not in enabled: continue
        one = Gio.SettingsSchemaSource.new_from_directory(folder, None, False) if os.path.exists(f'{folder}/gschemas.compiled') else source
        for name in one.list_schemas(False)[0]:
            if name.startswith('org.gnome.shell.extensions.'): add(Gio.Settings.new_full(one.lookup(name, False), None, None), uuid)
    for name in ['x', 'f4'] if version >= 45 else []:  # these are not in the settings
        owners.setdefault((frozenset({'super'} if name == 'x' else {'super', 'control'}), name), []).append('extension/keys.js')
    if version >= 45: owners.setdefault((frozenset({'super', 'shift'}), 's'), []).append('extension/snip.js')
    shared = {'+'.join([*sorted(k[0]), k[1]]): v for k, v in owners.items() if len(v) > 1}
    return owners, shared
for _ in range(20):  # on its first start Tiling Shell takes these from GNOME, a moment after the desktop is ready
    owners, shared = shortcuts()
    if not shared: break
    time.sleep(0.5)
check('no two actions share a shortcut', len(owners) > 60 and not shared, f'{len(owners)} shortcuts {shared or ""}')

ev('Main.overview.hide()'); time.sleep(1)
ev("""const C = imports.gi.Clutter; const seat = (C.get_default_backend ? C.get_default_backend() : global.stage.get_context().get_backend()).get_default_seat();
  global.KB = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE); global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE)""")
daemon = subprocess.Popen(['/usr/libexec/gsd-media-keys'], env=dict(os.environ, PATH=f"{stubs}:{os.environ['PATH']}", WAYLAND_DISPLAY='wayland-0'),
                          stdout=open('/out/keys-daemon.log', 'w'), stderr=subprocess.STDOUT)
until('the settings daemon takes its shortcuts', 'Main.shellDBusService._grabbedAccelerators.size > 20', 20)
time.sleep(1)

files = "global.get_window_actors().map(a => a.meta_window).filter(w => /nautilus/i.test(w.get_wm_class() ?? '') && !w.skip_taskbar)"
shown = f'{files}.some(w => w.showing_on_its_workspace() && !w.minimized)'
key(SUPER, 'e'); until('Super+E: Files', f'{files}.length === 1', 40); time.sleep(2)

ev(f'{files}[0].activate(global.get_current_time())')
send([ALT], 1); send([TAB], 1); send([TAB], 0)
until('Alt+Tab: the carousel of windows', "!global.window_group.visible || Main.uiGroup.get_children().some(a => a.name === 'coverflow-alt-tab-background-group' && a.mapped)"); send([ALT], 0); time.sleep(0.5)
key(SUPER, TAB); until('Super+Tab: task view', 'Main.overview.visible'); time.sleep(0.7)
key(SUPER, TAB); until('Super+Tab again: back', '!Main.overview.visible')
for letter in 'dm':
    key(SUPER, letter); until(f'Super+{letter.upper()}: desktop', f'!({shown})'); time.sleep(0.5)
    key(SUPER, letter); until(f'Super+{letter.upper()} again: windows', shown); time.sleep(0.5)
key(SUPER, 'n'); until('Super+N: notifications and calendar', 'Main.panel.statusArea.dateMenu.menu.isOpen'); shot('notifications'); key(SUPER, 'n')
until('Super+N again: closed', '!Main.panel.statusArea.dateMenu.menu.isOpen')
search = "Main.extensionManager.lookup('search-light@icedman.github.com')?.stateObj"
has_search = 'search-light@icedman.github.com' in enabled
key(SUPER, 's'); until('Super+S: search', f'{search}._visible' if has_search and version >= 45 else 'Main.overview.visible'); time.sleep(0.7)
key(SUPER, 's'); until('Super+S again: closed', f'!Main.overview.visible && !{search}?._visible'); time.sleep(0.7)
if has_search:
    key(CONTROL, SUPER, SPACE); until('Ctrl+Super+Space: search', f'{search}._visible'); time.sleep(0.7)
    key(CONTROL, SUPER, SPACE); until('Ctrl+Super+Space again: closed', f'!{search}._visible')
time.sleep(0.7)
key(SUPER, 'r'); until('Super+R: run', "Main.uiGroup.get_children().concat(Main.layoutManager.modalDialogGroup.get_children()).some(a => a.mapped && /RunDialog/.test(a.constructor.name))"); shot('run')
key(ESCAPE); time.sleep(0.7)
key(PRINT); until('Print: screenshot', 'Main.screenshotUI.visible'); key(ESCAPE); until('Print: closed', '!Main.screenshotUI.visible'); time.sleep(0.5)
pictures = lambda: set(glob.glob(f'{home}/**/*.png', recursive=True))
before = pictures()
key(SUPER, PRINT); until('Super+Print: the screen in a file', lambda: len(pictures() - before) == 1)

for combination, line in ((SUPER, 'i'), 'gnome-control-center'), ((SUPER, 'u'), 'gnome-control-center universal-access'), ((SUPER, '.'), 'gnome-characters'), ((CONTROL, SHIFT, ESCAPE), 'gnome-system-monitor'):
    open(f'{home}/pressed', 'w').close()
    key(*combination); until(f'opens {line}', pressed(line))
open(f'{stubs}/gnome-system-monitor', 'w').write('#!/bin/sh\nexit 127\n')
key(CONTROL, SHIFT, ESCAPE); until('opens resources, without the other monitor', pressed('resources'))
if 'mine' in str(owners):
    key(SUPER, SHIFT, '9'); until('the shortcut of the user stays', pressed('mine'))

active = 'global.workspace_manager.get_active_workspace_index()'
key(SUPER, CONTROL, 'd'); until('Ctrl+Super+D: a new desktop', f'{active} === 1'); time.sleep(0.5)
key(SUPER, CONTROL, LEFT); until('Ctrl+Super+Left', f'{active} === 0'); time.sleep(0.5)
key(SUPER, CONTROL, RIGHT); until('Ctrl+Super+Right', f'{active} === 1'); time.sleep(0.5)
if version >= 45:
    # Two desktops with windows: closing the second one leaves its window in the first.
    window = subprocess.Popen([sys.executable, '-c', "import gi; gi.require_version('Gtk', '4.0')\nfrom gi.repository import GLib, Gtk\nGtk.init(); w = Gtk.Window(title='second'); w.present(); GLib.MainLoop().run()"], env=dict(os.environ, WAYLAND_DISPLAY='wayland-0', GDK_DEBUG='no-portals'))
    second = "global.get_window_actors().map(a => a.meta_window).find(w => w.title === 'second')"
    until('a window in the second desktop', f'{second}?.get_workspace().index() === 1 && global.workspace_manager.n_workspaces === 3', 20); time.sleep(0.5)
    key(SUPER, CONTROL, F4); until('Ctrl+Super+F4: closes the desktop', f'{active} === 0 && {second}.get_workspace().index() === 0 && global.workspace_manager.n_workspaces === 2')
    window.kill(); time.sleep(1)
    key(SUPER, 'a'); until('Super+A: quick settings', 'Main.panel.statusArea.quickSettings.menu.isOpen'); shot('quick'); key(SUPER, 'a'); until('Super+A again: closed', '!Main.panel.statusArea.quickSettings.menu.isOpen')
    if 'kiwimenu@kemma' in enabled:
        key(SUPER, 'x'); until('Super+X: system menu', 'Main.panel.statusArea.KiwiMenuButton.menu.isOpen'); time.sleep(0.5); shot('system'); key(ESCAPE); time.sleep(0.5)
else: key(SUPER, CONTROL, LEFT)
until('back in the first desktop', f'{active} === 0')

# New Document in Files, with the keys of a menu, in a folder where a click cannot fall on a file.
folder = f'{home}/empty'; os.makedirs(folder)
subprocess.Popen(['nautilus', '--new-window', folder], env=dict(os.environ, WAYLAND_DISPLAY='wayland-0'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
empty = f"{files}.find(w => w.title === 'empty')"
until('an empty folder', f'!!{empty}', 20); time.sleep(1)
ev(f'{empty}.activate(global.get_current_time())'); time.sleep(1)
x, y, w, h = ev(f'(r => [r.x, r.y, r.width, r.height])({empty}.get_frame_rect())')
now = 'imports.gi.GLib.get_monotonic_time()'
ev(f'global.P.notify_absolute_motion({now}, {x + w - 60}, {y + h - 40})'); time.sleep(0.2)
for down in 1, 0: ev(f'global.P.notify_button({now}, imports.gi.Clutter.BUTTON_SECONDARY, {down})'); time.sleep(0.1)
time.sleep(1); shot('menu'); key('d'); time.sleep(1); shot('new-document')
ours = os.listdir(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_TEMPLATES))
key(DOWN); key(RETURN); until('New Document: a file from our templates', lambda: any(name in ours for name in os.listdir(folder)))
time.sleep(1); shot('created'); key(ESCAPE); key(ESCAPE); time.sleep(0.5)
ev(f'{empty}.delete(global.get_current_time())'); until('its window closes', f'{files}.length === 1')

key(SUPER, '1'); time.sleep(1)
if version >= 45: key(SUPER, SHIFT, '1'); until('Super+Shift+1: another window', f'{files}.length === 2', 15); time.sleep(1)
count = ev(f'{files}.length')
ev(f'{files}[0].activate(global.get_current_time())'); time.sleep(0.5)
key(ALT, F4); until('Alt+F4: closes the window', f'{files}.length === {count - 1}')
daemon.terminate()
print(f'{len(failed)} failed', failed)
sys.exit(bool(failed))
