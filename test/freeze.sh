#!/usr/bin/env bash
# Settings that change while GNOME Shell collects its garbage, on the desktop that run.sh has installed, which calls this.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) >= 45 )) || exit 0 # it is about our extension
# The desktop icons of Ubuntu: the widgets read their settings.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gnome-shell-extension-desktop-icons-ng </dev/null >/dev/null
export XDG_CURRENT_DESKTOP=ubuntu:GNOME
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/freeze.log 2>&1 & pid=$!
bad=0
timeout 200 python3 "$here/freeze.py" || bad=1
end "$pid" || bad=1
gsettings reset org.gnome.desktop.interface cursor-blink-time
if grep -A12 -E 'JS ERROR|bonpland:|Gio\.Settings.*already disposed' /out/freeze.log | head -40; then bad=1; fi
(( bad == 0 )) || { echo "FAIL: a setting that changes, see above" >&2; exit 1; }
