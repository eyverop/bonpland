#!/usr/bin/env python3
"""The coloured icons of the sidebar of GNOME Settings, drawn here for bonpland.

    python3 gtk/icons.py            draw them and point each panel to its own
    python3 gtk/icons.py --remove   take them out

GNOME Settings takes the icon of a panel from its launcher and adds "-symbolic" to the name. A PNG with that name is
not recoloured by GTK (only "-symbolic.svg" and ".symbolic.png" are), so it keeps its colours, and no icon that other
programs use changes: each launcher is copied to the user with a name of ours in it.
"""
import os
import pathlib
import re
import sys

DATA = pathlib.Path(os.environ.get('XDG_DATA_HOME') or pathlib.Path.home() / '.local/share')
ICONS = DATA / 'icons/hicolor/128x128/apps'
LAUNCHERS = DATA / 'applications'
MARK = 'X-Bonpland-Icon=true'

# The two ends of the square, from top to bottom.
BLUE, GREEN, GREY = ('#1d9bff', '#0075f0'), ('#4cd964', '#2db84b'), ('#a4a4a9', '#7f7f85')
RED, PINK, BLACK = ('#ff5a52', '#f02d26'), ('#ff4a78', '#f2245a'), ('#2b2b2d', '#050506')
CYAN, PURPLE = ('#3fd0f2', '#10aede'), ('#8a86f0', '#625ad8')


def line(d, width=1.8):
    return f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


def fill(d):
    return f'<path d="{d}" fill="#fff"/>'


def circle(x, y, r, width=0):
    if width:
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="#fff" stroke-width="{width}"/>'
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff"/>'


# Drawn on a square of 24.
GEAR = (circle(12, 12, 7, 1.7) + circle(12, 12, 2.2, 1.5)
        + line('M12 12V5.5M12 12l5.6 3.3M12 12l-5.6 3.3', 1.4)
        + line('M12 3v1.6M12 19.4V21M3 12h1.6M19.4 12H21M5.6 5.6l1.2 1.2M17.2 17.2l1.2 1.2M18.4 5.6l-1.2 1.2M6.8 17.2l-1.2 1.2', 2))
GLOBE = circle(12, 12, 7.6, 1.5) + line('M4.6 12h14.8M12 4.4c-5 4.6-5 10.6 0 15.2M12 4.4c5 4.6 5 10.6 0 15.2', 1.4)
LOCK = line('M8.5 11V8.8a3.5 3.5 0 0 1 7 0V11', 1.8) + '<rect x="6.5" y="10.8" width="11" height="8.4" rx="2" fill="#fff"/>'

ART = {
    'wifi': (BLUE, line('M4.6 10.2a10.6 10.6 0 0 1 14.8 0M7.6 13.4a6.3 6.3 0 0 1 8.8 0', 2.2) + fill('M12 18.6 9.6 16.1a3.4 3.4 0 0 1 4.8 0z')),
    'network': (BLUE, GLOBE),
    'wwan': (GREEN, circle(12, 9.5, 1.8) + line('M12 11v8M8.4 12.8a4.8 4.8 0 0 1 0-6.6M15.6 6.2a4.8 4.8 0 0 1 0 6.6M5.9 15a8.3 8.3 0 0 1 0-11M18.1 4a8.3 8.3 0 0 1 0 11', 1.6)),
    'bluetooth': (BLUE, line('M7.5 8 16 15.9 12 19.6V4.4L16 8.1 7.5 16', 1.7)),
    'display': (BLUE, circle(12, 12, 3.6) + line('M12 4v1.8M12 18.2V20M4 12h1.8M18.2 12H20M6.3 6.3l1.3 1.3M16.4 16.4l1.3 1.3M17.7 6.3l-1.3 1.3M7.6 16.4l-1.3 1.3')),
    'sound': (PINK, fill('M4.5 9.5h3L12 5.6v12.8L7.5 14.5h-3z') + line('M14.6 9.2a4 4 0 0 1 0 5.6M17.2 7a7.2 7.2 0 0 1 0 10')),
    'power': (GREEN, '<rect x="3.5" y="7.5" width="15" height="9" rx="2.6" fill="none" stroke="#fff" stroke-width="1.5"/>'
              '<rect x="5.3" y="9.3" width="11.4" height="5.4" rx="1.3" fill="#fff"/>' + line('M20.8 10.6v2.8', 1.6)),
    'multitasking': (BLACK, '<rect x="4" y="5" width="16" height="14" rx="3" fill="none" stroke="#fff" stroke-width="1.6"/>' + line('M7 15.8h10', 2.4)),
    'background': (BLACK, circle(12, 12, 7.6, 1.6) + fill('M12 7.2a4.8 4.8 0 0 1 0 9.6z')),
    'applications': (BLUE, ''.join(f'<rect x="{x}" y="{y}" width="6.4" height="6.4" rx="1.8" fill="#fff"/>' for x in (5, 12.6) for y in (5, 12.6))),
    'notifications': (RED, fill('M12 3.8a5.4 5.4 0 0 0-5.4 5.4c0 3.6-1 4.9-1.9 6v.9h14.6v-.9c-.9-1.1-1.9-2.400-1.900-6A5.4 5.4 0 0 0 12 3.8zM9.8 17.6a2.2 2.2 0 0 0 4.4 0z')),
    'search': (GREY, circle(10.6, 10.6, 5.2, 2) + line('M14.6 14.6 19 19', 2.4)),
    'online-accounts': (BLUE, circle(12, 12, 3.2, 1.7) + line('M15.2 8.8v5c0 2.6 4 2.6 4-1.8a7.2 7.2 0 1 0-3.4 6.1', 1.7)),
    'sharing': (GREY, line('M8.5 10H7v9h10v-9h-1.500M12 14V4.500M9 7.200l3-3 3 3')),
    'wellbeing': (PURPLE, line('M7.5 4.500h9M7.500 19.500h9M8.500 4.500c0 4 3.500 5 3.500 7.500s-3.500 3.500-3.500 7.500M15.500 4.500c0 4-3.500 5-3.500 7.500s3.500 3.500 3.500 7.500', 1.700) + fill('M9.500 18.500 12 15.500l2.500 3z')),
    'mouse': (GREY, '<rect x="7" y="3.8" width="10" height="16.4" rx="5" fill="none" stroke="#fff" stroke-width="1.7"/>' + line('M12 7.200v3.300', 2)),
    'keyboard': (GREY, '<rect x="3.500" y="6.500" width="17" height="11" rx="2.500" fill="none" stroke="#fff" stroke-width="1.500"/>'
                 + line('M6.800 9.800h.1M10.200 9.800h.1M13.700 9.800h.1M17.100 9.800h.1M8 14h8', 1.700)),
    'color': (GREY, circle(12, 8.600, 4, 1.600) + circle(8.800, 14.200, 4, 1.600) + circle(15.200, 14.200, 4, 1.600)),
    'printers': (GREY, line('M8 8.500V4.500h8v4M7.500 16.500h-3v-8h15v8h-3', 1.700) + '<rect x="7.5" y="13.5" width="9" height="6.5" rx="1" fill="#fff"/>'),
    'wacom': (GREY, line('M5 19l1.200-4.200L15.500 5.500a2.100 2.100 0 0 1 3 3L9.200 17.800zM13.800 7.200l3 3', 1.700)),
    'universal-access': (BLUE, circle(12, 12, 8, 1.500) + circle(12, 8, 1.500) + line('M7.500 10.300l4.500 1 4.500-1M12 11.300v2.700l-2 4M12 14l2 4', 1.500)),
    'privacy': (BLUE, LOCK),
    'system': (GREY, GEAR),
    'ubuntu': (GREY, '<rect x="3.5" y="5" width="17" height="11.5" rx="2" fill="none" stroke="#fff" stroke-width="1.6"/>' + line('M9 20h6M12 16.500V20')),
    'lock': (BLACK, LOCK),
    'region': (BLUE, GLOBE),
    'datetime': (BLUE, circle(12, 12, 7.600, 1.700) + line('M12 7.500V12l3.200 2')),
    'user-accounts': (BLUE, circle(12, 8.400, 3.600) + fill('M5 19.500c0-4 3-6 7-6s7 2 7 6z')),
    'default-apps': (GREY, fill('m12 4 2.300 5 5.400.600-4 3.700 1.100 5.400L12 16l-4.800 2.700 1.100-5.400-4-3.700 5.400-.600z')),
    'removable-media': (GREY, fill('M12 5l7 8.500H5zM5 16h14v3H5z')),
    'info-overview': (GREY, circle(12, 12, 7.600, 1.700) + line('M12 11v5M12 7.800h.1', 2.200)),
    'thunderbolt': (GREY, fill('M13.500 3 6.500 13h4.200L9.500 21l8-11h-4.500z')),
    'camera': (GREY, fill('M4 8h3.500L9 5.500h6L16.500 8H20v11H4zM12 10a3.300 3.300 0 1 0 0 6.600 3.300 3.300 0 0 0 0-6.600z')),
    'location': (BLUE, fill('M19.500 4.500 12.800 20l-1.300-7.500L4 11.200z')),
    'microphone': (GREY, '<rect x="9.3" y="3.8" width="5.4" height="10" rx="2.7" fill="#fff"/>' + line('M6.500 11.500a5.500 5.500 0 0 0 11 0M12 17v3')),
    'diagnostics': (BLUE, line('M4 13h3.500l2-6 4 11 2.500-7 1 2h3')),
    'usage': (GREY, circle(12, 12, 7.600, 1.700) + line('M12 4.400V12l5.400 5.400')),
    'screen': (BLACK, LOCK),
    'file-history': (GREY, circle(12, 12, 7.600, 1.700) + line('M12 8v4.500h3.500')),
    'firmware-security': (GREY, line('M12 4l7 2.500v5c0 4.500-3 7-7 8.500-4-1.500-7-4-7-8.500v-5z')),
}


def svg(colours, glyph):
    top, bottom = colours
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24">'
            f'<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
            '<rect x=".4" y=".4" width="23.2" height="23.2" rx="6.2" fill="url(#g)"/>'
            '<rect x=".65" y=".65" width="22.7" height="22.7" rx="5.95" fill="none" stroke="#fff" stroke-opacity=".22" stroke-width=".5"/>'
            f'<g transform="translate(12 12) scale(.94) translate(-12 -12)">{glyph}</g></svg>')


def draw(name, art):
    import gi
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf
    loader = GdkPixbuf.PixbufLoader.new_with_type('svg')
    loader.write(svg(*art).encode())
    loader.close()
    for suffix in ('-symbolic', ''):  # Settings asks for the first, the search of the desktop for the second
        loader.get_pixbuf().savev(str(ICONS / f'bonpland-settings-{name}{suffix}.png'), 'png', [], [])


def refresh():
    hicolor = DATA / 'icons/hicolor'
    if (hicolor / 'icon-theme.cache').exists():
        os.system(f'gtk-update-icon-cache -q -f -t "{hicolor}" 2>/dev/null')
    elif hicolor.is_dir():
        os.utime(hicolor)  # running programs look at the date of the folder


def remove():
    for launcher in LAUNCHERS.glob('gnome-*-panel.desktop'):
        if MARK in launcher.read_text(encoding='utf-8').splitlines():
            launcher.unlink()
    for icon in ICONS.glob('bonpland-settings-*.png'):
        icon.unlink()
    refresh()


def main():
    ICONS.mkdir(parents=True, exist_ok=True)
    LAUNCHERS.mkdir(parents=True, exist_ok=True)
    system = [pathlib.Path(p) / 'applications' for p in (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':') if p]
    done = set()
    for folder in system + [pathlib.Path('/usr/share/applications')]:
        for source in folder.glob('gnome-*-panel.desktop'):
            name = source.name[len('gnome-'):-len('-panel.desktop')]
            target = LAUNCHERS / source.name
            if name not in ART or name in done or (target.exists() and MARK not in target.read_text(encoding='utf-8').splitlines()):
                continue  # no drawing for it, or the user already has a launcher of their own
            draw(name, ART[name])
            text = re.sub(r'(?m)^Icon=.*$', f'Icon=bonpland-settings-{name}\n{MARK}', source.read_text(encoding='utf-8'), count=1)
            target.write_text(text, encoding='utf-8')
            done.add(name)
    refresh()
    print(f'{len(done)} icons for GNOME Settings')


if __name__ == '__main__':
    remove() if sys.argv[1:] == ['--remove'] else main()
