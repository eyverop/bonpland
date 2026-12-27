#!/usr/bin/env bash
# TEMPORARY: which part of the Files extension ends Files
export WAYLAND_DISPLAY=wayland-0; e=~/.local/share/nautilus-python/extensions; f=$e/bonpland-files.py
sudo apt-get install -y -qq gdb >/dev/null 2>&1; nautilus --version; dpkg -l | grep -E 'nautilus|python3-gi' | awk '{print $2,$3}'
try() { rm -rf $e/__pycache__; nautilus -q >/dev/null 2>&1; sleep 1; timeout 15 gdb -q -batch -ex 'set confirm off' -ex 'handle SIGPIPE nostop' -ex run -ex 'bt 14' --args nautilus --new-window /usr/share/doc >/tmp/log 2>&1; echo "=== $1: $(grep -c SIG /tmp/log) signals"; grep -aE '^#|SIG[A-Z]+,|Traceback|Error|assert' /tmp/log | cut -c1-220 | head -16; }
mkdir -p $e; rm -f $f; try "only the package"
echo 'import gi' > $f; try "import gi"
printf 'import gi\ngi.require_version("Gtk", "4.0")\nfrom gi.repository import Gtk\n' > $f; try "import Gtk"
cp /repo/scroll/bonpland-files.py $f; try "as it is"
sed "s/^def opened(windows, at, _removed, added):/def opened(*a):\n    GLib.idle_add(later, *a)\n\n\ndef later(windows, at, _removed, added):/" /repo/scroll/bonpland-files.py > $f; try "later"
sed "s/^    windows.connect.*//" /repo/scroll/bonpland-files.py > $f; try "without watching"
sed "s/^        windows.get_item(n).add_controller(click)/        windows.get_item(n)/" /repo/scroll/bonpland-files.py > $f; try "without adding"
