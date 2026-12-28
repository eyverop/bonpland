#!/usr/bin/env bash
# The widgets of the desktop on the desktop that run.sh has installed, which calls this.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) >= 45 )) || exit 0 # they are part of our extension
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gir1.2-gtk-4.0 </dev/null >/dev/null
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true
export XDG_CURRENT_DESKTOP=ubuntu:GNOME # as in a real session: without it the desktop icons of 26.04 do not start
rm -f ~/.local/share/bonpland/widgets.json
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/widgets.log 2>&1 & pid=$!
bad=0
timeout 200 python3 "$here/widgets.py" || bad=1
end "$pid" || bad=1
rm -f ~/.local/share/bonpland/widgets.json
if grep -A12 -E 'JS ERROR|bonpland:' /out/widgets.log | head -40; then bad=1; fi
(( bad == 0 )) || { echo "FAIL: the widgets, see above" >&2; exit 1; }
