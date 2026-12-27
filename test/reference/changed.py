import subprocess, sys
from gi.repository import GLib

def read(text):
    ini, values = GLib.KeyFile(), {}
    ini.load_from_data(text, len(text.encode()), GLib.KeyFileFlags.NONE)
    for section in ini.get_groups()[0]:
        for key in ini.get_keys(section)[0]:
            values[section, key] = GLib.Variant.parse(None, ini.get_value(section, key), None, None).print_(True)
    return values

last, new = (read(open(name, encoding='utf-8').read()) for name in sys.argv[1:])
now = read(subprocess.run(['dconf', 'dump', '/'], check=True, capture_output=True, text=True).stdout)
for (section, key), value in new.items():
    if now.get((section, key)) == last.get((section, key)) != value:
        print(f'[{section}]\n{key}={value}')
