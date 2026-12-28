#!/usr/bin/env bash
# Liquid Glass, the look of the icons and their switches in Settings, on the desktop that run.sh has installed, which calls this.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) >= 46 )) || exit 0
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gir1.2-gtk-4.0 gir1.2-atspi-2.0 at-spi2-core gnome-control-center nautilus gnome-calculator </dev/null >/dev/null
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true
export XDG_CURRENT_DESKTOP=ubuntu:GNOME WAYLAND_DISPLAY=wayland-0 GDK_BACKEND=wayland ADW_DISABLE_PORTAL=1 GDK_DEBUG=no-portals
if command -v dbus-update-activation-environment >/dev/null; then dbus-update-activation-environment --systemd XDG_CURRENT_DESKTOP WAYLAND_DISPLAY GDK_BACKEND ADW_DISABLE_PORTAL GDK_DEBUG
else systemctl --user import-environment XDG_CURRENT_DESKTOP WAYLAND_DISPLAY GDK_BACKEND ADW_DISABLE_PORTAL GDK_DEBUG; fi # 26.10
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu # its dock, in 26.10
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/glass.log 2>&1 & pid=$!
bad=0
timeout "${GLASS_TIME:-700}" python3 "$here/glass.py" "$@" || bad=1
kill "$pid"; wait "$pid" || true
if grep -A12 -E 'JS ERROR|bonpland:' /out/glass.log | head -60; then bad=1; fi
(( bad == 0 )) || { echo "FAIL: Liquid Glass, see above" >&2; exit 1; }
