import os, re, sys, uuid
from gi.repository import Gio

ours = sys.argv[1:]
# Two docks, or two that move windows, get in the way of each other.
others = (['ubuntu-dock@ubuntu.com', 'dash-to-dock@micxgx.gmail.com'] if 'dash2dock-lite@icedman.github.com' in ours else [])
others += (['tiling-assistant@ubuntu.com', 'tiling-assistant@leleat-on-github'] if 'tilingshell@ferrarodomenico.com' in ours else [])
shell = Gio.Settings.new('org.gnome.shell')
# Coverflow Alt-Tab is from older versions of this script.
enabled = [e for e in shell.get_strv('enabled-extensions') if e not in ours + ['CoverflowAltTab@palatis.blogspot.com']]
enabled = [e for e in enabled if e not in others]
disabled = [e for e in shell.get_strv('disabled-extensions') if e not in ours + others] + others
shell.set_strv('enabled-extensions', enabled + ours)
shell.set_strv('disabled-extensions', disabled)

if 'kiwi@kemma' in ours:
    # Its clock and notifications in the corner, windows that open with a quick fade, the bar at the top edge in full screen
    # and the desktop after the login. Other parts of it rewrite the GTK and Firefox themes.
    schemas = os.path.expanduser('~/.local/share/gnome-shell/extensions/kiwi@kemma/schemas')
    schema = Gio.SettingsSchemaSource.new_from_directory(schemas, None, False).lookup('org.gnome.shell.extensions.kiwi', False)
    kiwi = Gio.Settings.new_full(schema, None, None)
    for key in schema.list_keys():
        if schema.get_key(key).get_value_type().dup_string() == 'b':
            kiwi.set_boolean(key, key in ('move-calendar-right', 'keep-notification-panel', 'reduce-window-animations', 'panel-hover-fullscreen', 'skip-overview-on-login'))
    if schema.has_key('notification-indicator-style'):
        kiwi.set_string('notification-indicator-style', 'symbolic') # not a red dot

# Our shortcuts go next to the ones that the user made, and where both want the same keys, the user's stay.
media = Gio.Settings.new('org.gnome.settings-daemon.plugins.media-keys')
base = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/'
def keys(text):
    *modifiers, key = re.findall('[^<>]+', re.sub('primary|ctrl', 'control', text.lower())) or ['']
    return frozenset(modifiers), key
binding = lambda path: keys(Gio.Settings.new_with_path('org.gnome.settings-daemon.plugins.media-keys.custom-keybinding', path).get_string('binding'))
own = [f'{base}bonpland-{name}/' for name in ('monitor', 'emoji', 'accessibility')]
theirs = [path for path in media.get_strv('custom-keybindings') if path not in own]
taken = {binding(path) for path in theirs}
if os.environ['UPDATE']: # only what the last version did not have: the user may have removed the others
    last = open(os.environ['LAST'], encoding='utf-8').read()
    theirs, own = media.get_strv('custom-keybindings'), [path for path in own if f'[{path.strip("/")}]' not in last]
media.set_strv('custom-keybindings', theirs + [path for path in own if binding(path) not in taken])
for name in 'org.gnome.desktop.wm.keybindings', 'org.gnome.shell.keybindings', 'org.gnome.settings-daemon.plugins.media-keys':
    settings = Gio.Settings.new(name)
    for key in settings.props.settings_schema.list_keys():
        value = settings.get_value(key)
        if key != 'custom-keybindings' and value.get_type_string() == 'as' and any(keys(one) in taken for one in value.unpack()):
            settings.set_strv(key, [one for one in value.unpack() if keys(one) not in taken])

if os.environ['UPDATE']: # the rest belongs to the user since the first install
    Gio.Settings.sync()
    sys.exit()
shell.set_boolean('disable-user-extensions', False)

dirs = [os.path.expanduser('~/.local/share')]
dirs += os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':') + ['/var/lib/snapd/desktop']
dock = [  # left to right; the first one installed of each row
    ['org.gnome.Nautilus'],
    ['org.gnome.eog', 'org.gnome.Loupe'],
    ['org.gnome.Totem', 'org.gnome.Showtime'],
    ['org.gnome.Calendar'],
    ['top.eyver.bonpland.Notes'],
    ['google-chrome', 'firefox_firefox', 'firefox', 'firefox-esr', 'org.mozilla.firefox'],
    ['org.gnome.Shotwell', 'shotwell'],
    ['org.gnome.Ptyxis', 'org.gnome.Terminal'],
    ['org.gnome.SystemMonitor', 'gnome-system-monitor', 'net.nokyan.Resources'],
]
exists = lambda app: any(os.path.exists(f'{d}/applications/{app}.desktop') for d in dirs)
pinned = [next(filter(exists, row), None) for row in dock]
shell.set_strv('favorite-apps', [f'{app}.desktop' for app in pinned if app])

# Terminal: the colours of the theme and a slightly clear background, instead of Ubuntu's purple.
installed = lambda name: Gio.SettingsSchemaSource.get_default().lookup(name, True)
if installed('org.gnome.Terminal.ProfilesList'):
    profile = Gio.Settings.new('org.gnome.Terminal.ProfilesList').get_string('default')
    profile = Gio.Settings.new_with_path('org.gnome.Terminal.Legacy.Profile', f'/org/gnome/terminal/legacy/profiles:/:{profile}/')
    profile.set_boolean('use-theme-colors', True)
    if 'use-transparent-background' in profile.props.settings_schema.list_keys(): # added by Ubuntu
        profile.set_boolean('use-transparent-background', True)
        profile.set_int('background-transparency-percent', 12)
if installed('org.gnome.Ptyxis'):
    ptyxis = Gio.Settings.new('org.gnome.Ptyxis')
    if 'interface-style' in ptyxis.props.settings_schema.list_keys():
        ptyxis.set_string('interface-style', 'system') # light and dark with the desktop
    profile = ptyxis.get_string('default-profile-uuid')
    if not profile: # never opened
        profile = uuid.uuid4().hex
        ptyxis.set_strv('profile-uuids', [profile])
        ptyxis.set_string('default-profile-uuid', profile)
    profile = Gio.Settings.new_with_path('org.gnome.Ptyxis.Profile', f'/org/gnome/Ptyxis/Profiles/{profile}/')
    profile.set_string('palette', 'gnome')
    profile.set_double('opacity', 0.88)
Gio.Settings.sync()
