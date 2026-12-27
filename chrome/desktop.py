"""GNOME browser defaults and the GTK palette Chrome reads on Linux."""
import json
import os
import re
import sys
from pathlib import Path

HOME = Path.home()
STATE = HOME / '.local/share/bonpland/chrome/previous.json'
TYPES = ('x-scheme-handler/http', 'x-scheme-handler/https', 'text/html', 'application/xhtml+xml')
CHROME = 'google-chrome.desktop'
BEGIN = '/* bonpland: Golden Gate for Chromium */'
END = '/* end bonpland: Golden Gate */'
BLOCK = re.compile(r'\n' + re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\n', re.S)


def palette(dark):
    # Chromium creates a window.background and adds .chromium to its GTK
    # color probes. They sample flat colors, not the geometry of a widget.
    if dark:
        bar, frame, field, ink, muted, rim = '#303135', '#242529', '#202125', '#f7f7fa', '#adaeb5', '#48494e'
    else:
        bar, frame, field, ink, muted, rim = '#f9f9fa', '#e7e8ec', '#ffffff', '#222328', '#686970', '#d5d6da'
    return f"""
{BEGIN}
window.background.chromium {{
  background-image: none;
  background-color: {bar};
  color: {ink};
}}
window.chromium headerbar.titlebar, window.chromium menubar {{
  background-image: none;
  background-color: {frame};
  border-color: {rim};
  color: {ink};
}}
window.chromium headerbar.titlebar label.title {{ color: {ink}; }}
window.chromium headerbar.titlebar:backdrop label.title {{ color: {muted}; }}
window.chromium entry, window.chromium textview text {{
  background-image: none;
  background-color: {field};
  color: {ink};
  border-color: {rim};
}}
window.chromium entry:focus {{ border-color: #0a84ff; }}
window.chromium entry selection, window.chromium menuitem:hover {{
  background-image: none;
  background-color: #007aff;
  color: white;
}}
{END}
"""


def style(home, restore=False):
    # Only Bonpland's own theme variants. GTK 4.20 combines them afterwards
    # in follow_style(). Never follow a link out of the user's theme folders.
    bases = (home / '.themes', home / '.local/share/themes', home / '.config/gtk-4.0')
    done = set()
    for variant in ('Light', 'Dark'):
        candidates = [bases[2] / f'gtk-{variant}.css']
        for base in bases[:2]:
            for suffix in ('', '-solid'):
                folder = base / f'MacTahoe-{variant}{suffix}' / 'gtk-3.0'
                candidates.append(folder / 'gtk.css')
                if variant == 'Dark':
                    candidates.append(folder / 'gtk-dark.css')
        for path in candidates:
            if not path.is_file():
                continue
            real = path.resolve()
            if real in done or not any(base in real.parents for base in bases):
                continue
            done.add(real)
            old = real.read_text(encoding='utf-8')
            new = BLOCK.sub('', old)
            if not restore:
                new += palette(variant == 'Dark')
            if new != old:
                real.write_text(new, encoding='utf-8')
    return len(done)


def defaults(mode, gio, state=STATE):
    def current(mime):
        app = gio.AppInfo.get_default_for_type(mime, False)
        return app.get_id() if app else None

    if mode == 'remember':
        if not state.exists():
            values = {mime: current(mime) for mime in TYPES}
            with state.open('x', encoding='utf-8') as f:
                json.dump(values, f)
        return
    if mode == 'update' or not state.exists():
        return
    previous = json.loads(state.read_text(encoding='utf-8'))
    try:
        from gi.repository import GioUnix  # where GLib 2.80 and later keep it
        launcher = GioUnix.DesktopAppInfo
    except (ImportError, AttributeError):
        launcher = gio.DesktopAppInfo
    for mime in TYPES:
        target = CHROME
        if mode == 'restore':
            if current(mime) != CHROME:
                continue  # the user made a different choice
            target = previous.get(mime)
            if not target:
                # Do not clear other programs' associations with this type.
                continue
        if current(mime) == target:
            continue
        app = launcher.new(target)
        if app:
            app.set_as_default_for_type(mime)
        elif mode == 'install':
            raise SystemExit(f'Missing Chrome desktop launcher: {target}')
        else:
            print(f'Previous handler for {mime} is no longer installed: {target}', file=sys.stderr)
    if mode == 'restore':
        state.unlink()


if __name__ == '__main__':
    from gi.repository import Gio
    action = sys.argv[1]
    if action not in ('remember', 'install', 'update', 'restore'):
        raise SystemExit(2)
    defaults(action, Gio)
    if action != 'remember':
        count = style(HOME, restore=action == 'restore')
        if action != 'restore':
            print(f'    Golden Gate for Chrome: {count} GTK theme files.')
