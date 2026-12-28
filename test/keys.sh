#!/usr/bin/env bash
# The shortcuts of Windows 11 on the desktop that run.sh has installed, which calls this. It presses them on a virtual keyboard.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true # see snip.sh
# Programs that only say that they were opened, instead of the real ones.
export XDG_CURRENT_DESKTOP=ubuntu:GNOME # without it, GNOME does not take its own defaults, such as desktops that come and go
stubs=~/stubs; mkdir -p "$stubs" ~/.local/share/applications; : > ~/pressed
for name in gnome-control-center gnome-characters gnome-system-monitor resources mine; do
  printf '#!/bin/sh\necho "%s $*" >> ~/pressed\n' "$name" > "$stubs/$name"; chmod +x "$stubs/$name"
done
for id in gnome-control-center org.gnome.Settings; do printf '[Desktop Entry]\nType=Application\nName=Settings\nIcon=gnome-control-center\nExec=%s/gnome-control-center\n' "$stubs" > ~/.local/share/applications/$id.desktop; done
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/keys.log 2>&1 & shell=$!
# Files is started by D-Bus, which must know where the screen is.
gdbus call --session -d org.freedesktop.DBus -o /org/freedesktop/DBus -m org.freedesktop.DBus.UpdateActivationEnvironment "{'WAYLAND_DISPLAY': 'wayland-0', 'XDG_CURRENT_DESKTOP': '$XDG_CURRENT_DESKTOP', 'GTK_A11Y': 'none'}" >/dev/null
systemctl --user set-environment WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=$XDG_CURRENT_DESKTOP GTK_A11Y=none
bad=0
timeout 200 python3 "$here/keys.py" "$stubs" || bad=1
grep -E 'JS ERROR|CRITICAL|bonpland' /out/keys.log | sort | uniq -c | head -20 || true
pkill -u "$(id -u)" gsd-media-keys || true; pkill -u "$(id -u)" nautilus || true
end "$shell" || bad=1
for id in gnome-control-center org.gnome.Settings; do unlink ~/.local/share/applications/$id.desktop; done
(( bad == 0 )) || { echo "FAIL: the shortcuts, see above" >&2; exit 1; }
