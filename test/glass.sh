#!/usr/bin/env bash
# Liquid Glass, the look of the icons and their switches in Settings, on the desktop that run.sh has installed, which calls this.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) >= 46 )) || exit 0
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gir1.2-gtk-4.0 gir1.2-atspi-2.0 at-spi2-core gnome-control-center nautilus gnome-calculator </dev/null >/dev/null
export XDG_CURRENT_DESKTOP=ubuntu:GNOME WAYLAND_DISPLAY=wayland-0 GDK_BACKEND=wayland
# A real portal: Calendar does not open without one, and Nautilus 51 reads the dark style only there.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends xdg-desktop-portal xdg-desktop-portal-gtk </dev/null >/dev/null
mkdir -p ~/.config/xdg-desktop-portal
printf '%s\n' '[preferred]' 'default=gtk' > ~/.config/xdg-desktop-portal/portals.conf
if command -v dbus-update-activation-environment >/dev/null; then dbus-update-activation-environment --systemd XDG_CURRENT_DESKTOP WAYLAND_DISPLAY GDK_BACKEND
else systemctl --user import-environment XDG_CURRENT_DESKTOP WAYLAND_DISPLAY GDK_BACKEND; fi # 26.10
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu # its dock, in 26.10
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/glass.log 2>&1 & pid=$!
# Started by hand: the units of the portal belong to a graphical session, which the container has not.
for (( i = 0; i < 60; i++ )); do [[ -S $XDG_RUNTIME_DIR/wayland-0 ]] && break; sleep 0.5; done
portals=()
for name in -gtk:org.freedesktop.impl.portal.desktop.gtk :org.freedesktop.portal.Desktop; do
  program=xdg-desktop-portal${name%%:*}
  "/usr/libexec/$program" -r -v >"/out/$program.log" 2>&1 & portals+=($!)
  gdbus wait --session --timeout 60 "${name#*:}" || { tail -n 40 "/out/$program.log"; echo "FAIL: $program does not start" >&2; exit 1; }
done
bad=0
timeout 400 python3 "$here/glass.py" || bad=1
kill "${portals[@]}" 2>/dev/null || true
end "$pid" || bad=1
if grep -A12 -E 'JS ERROR|bonpland:' /out/glass.log | head -60; then bad=1; fi
(( bad == 0 )) || { echo "FAIL: Liquid Glass, see above" >&2; exit 1; }
