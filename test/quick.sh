#!/usr/bin/env bash
# TEMPORARY: only the scrolling, without the rest of the install.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  [[ $(. /etc/os-release; echo $ID) != debian ]] || apt-get install -y -qq adwaita-icon-theme >/dev/null
  apt-get install -y -qq --no-install-recommends sudo systemd-sysv libpam-systemd dbus-user-session gnome-shell libgl1-mesa-dri libegl1 xwayland nautilus dconf-cli python3-gi libglib2.0-bin librsvg2-common python3-nautilus xdg-utils imagemagick adwaita-icon-theme >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester; exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$0"
fi
sudo install -D /repo/scroll/bonpland-scroll /usr/local/libexec/bonpland-scroll
sudo install -m 644 /repo/scroll/bonpland-scroll.service /etc/systemd/system/
sudo systemctl daemon-reload; sudo systemctl start bonpland-scroll
mkdir -p ~/.local/share/gnome-shell/extensions; (( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) < 49 )) || install -D /repo/scroll/bonpland-files.py ~/.local/share/nautilus-python/extensions/bonpland-files.py; mkdir -p ~/.local/share/applications; cp -r /repo/extension ~/.local/share/gnome-shell/extensions/bonpland@eyverop
[[ ! -e /repo/broken ]] || sed -i '/inhibit_unfocus/d; /^    if (!\?visible)$/d' ~/.local/share/gnome-shell/extensions/bonpland@eyverop/scroll.js

gsettings set org.gnome.shell enabled-extensions "['bonpland@eyverop']"
gsettings set org.gnome.desktop.interface enable-hot-corners false # as the install does
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/shell.log 2>&1 &
call() { gdbus call --session --timeout 20 -d org.gnome.Shell -o "$1" -m "$2" "${@:3}"; }
for _ in $(seq 40); do [[ $(call /org/gnome/Shell org.gnome.Shell.Eval 'Main.layoutManager._startingUp' 2>/dev/null) != *false* ]] || break; sleep 1; done; sleep 4
WAYLAND_DISPLAY=wayland-0 nautilus --new-window /usr/share/doc >/out/nautilus.log 2>&1 &
sleep 8; echo NAUTILUS; pgrep -a nautilus || echo dead; tail -30 /out/nautilus.log
ok=0; python3 -u /repo/test/wheel.py shell || ok=1
grep -iE 'JS ERROR|error in extension|bonpland|CRITICAL' -A4 /out/shell.log | head -40 || true
exit $ok
