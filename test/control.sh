#!/usr/bin/env bash
# The switches of Control Center, on the desktop that run.sh has installed, which calls this. Debian does it in vm.sh.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) >= 46 )) || exit 0
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi </dev/null >/dev/null
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true
export XDG_CURRENT_DESKTOP=ubuntu:GNOME # the icons of the desktop ask for it
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/control.log 2>&1 & pid=$!
bad=0
for scheme in default prefer-dark; do
  gsettings set org.gnome.desktop.interface color-scheme "$scheme"; sleep 5
  CONTROL_OUT=/out PHOTO_SCHEME=$scheme timeout 120 python3 -u "$here/control.py" || bad=1
done
gsettings set org.gnome.desktop.interface color-scheme default
end "$pid" || bad=1
if grep -A12 -E 'JS ERROR|bonpland:' /out/control.log | head -60; then bad=1; fi
(( bad == 0 )) || { echo "FAIL: Control Center, see above" >&2; exit 1; }
