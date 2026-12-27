#!/usr/bin/env bash
# Records real sessions of the ref that is checked out, for the README and the film. "setup" builds the image.
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)
if [[ ${1:-} == setup ]]; then
  bash "$here/../run.sh" setup || exit 1
  for p in ubuntu-wallpapers yaru-theme-icon yaru-theme-gtk fonts-ubuntu fonts-noto-color-emoji ubuntu-settings gnome-text-editor ptyxis gnome-calculator \
    xdg-user-dirs adwaita-icon-theme gnome-shell-ubuntu-extensions mutter-common-bin gnome-control-center gnome-sushi loupe gir1.2-adw-1 lsb-release \
    xdg-desktop-portal-gnome pipewire pipewire-bin wireplumber gstreamer1.0-tools gstreamer1.0-pipewire gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-ugly procps gir1.2-atspi-2.0 at-spi2-core curl; do
    apt-get install -y -qq --no-install-recommends "$p" >/dev/null 2>&1 || echo "no $p"
  done
  exit 0
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  systemctl mask --now udisks2 || true
  chfn -f Alex tester || true
  usermod -s /bin/bash tester # without it the terminal runs sh, which never reads .bashrc
  exec sudo -u tester -H env -u SUDO_USER SCALE="${SCALE:-2}" SLOW="${SLOW:-8}" ONLY="${ONLY:-}" XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/run.sh"
fi
cd ~ || exit
xdg-user-dirs-update
mkdir -p Documents/{Invoices,Projects,Photos} Downloads Pictures
echo 'Lake Tahoe was first mapped as Lake Bonpland.' > Documents/lake.txt
cp /usr/share/backgrounds/*.{png,jpg,webp} Pictures/ 2>/dev/null
# The ref under test, writable as a clone is.
mkdir src && (cd "$here/../.." && tar c --exclude=.git --exclude=out .) | tar x -C src
# The line typed on camera is the public one; here it serves the script of this ref, which is not on main yet.
cat >> .bashrc <<'B'
PS1='\[\e[1;32m\]~\[\e[0m\] $ '
export BONPLAND_SOURCE=$HOME/src BONPLAND_NO_RESTART=1
curl() { if [[ $* == *eyverop/bonpland/main/install.sh ]]; then touch /tmp/served; sed 's|^main "$@"$|main "$@"; touch /tmp/installed|; s|^  failure() { |&echo "$*" >> /out/failures.log; |' "$HOME/src/install.sh"; else command curl "$@"; fi; }
B
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
# Without the type of session Chrome goes through Xwayland, where nobody gives it the settings of the desktop.
export XDG_SESSION_TYPE=wayland WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=ubuntu:GNOME ADW_DISABLE_PORTAL=1
dbus-update-activation-environment --systemd XDG_SESSION_TYPE XDG_CURRENT_DESKTOP WAYLAND_DISPLAY ADW_DISABLE_PORTAL
# Portals only start inside a graphical session, which a real login has and this container does not.
mkdir -p ~/.config/systemd/user
printf '[Unit]\nBindsTo=graphical-session.target\nBefore=graphical-session.target\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/true\n' > ~/.config/systemd/user/capture-session.service
# Without a real login the portals hang for 25 s and leave windows empty; portal.py answers in their place.
systemctl --user mask xdg-desktop-portal.service xdg-desktop-portal-gnome.service xdg-desktop-portal-gtk.service
systemctl --user daemon-reload
systemctl --user start pipewire wireplumber
gsettings set org.gnome.desktop.interface clock-show-weekday true
gsettings set org.gnome.desktop.interface cursor-blink false
gsettings set org.gnome.desktop.session idle-delay 0
python3 "$here/portal.py" 2>/out/portal.log &
exec python3 -u "$here/drive.py"
