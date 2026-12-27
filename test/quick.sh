#!/usr/bin/env bash
# TEMPORARY: only GSConnect, without the rest of the install.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo ca-certificates curl unzip systemd-sysv libpam-systemd dbus-user-session gnome-shell libgl1-mesa-dri libegl1 xwayland nautilus dconf-cli procps python3-gi libglib2.0-bin libglib2.0-dev-bin librsvg2-common adwaita-icon-theme >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester; exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$0"
fi
source <(sed '$d' /repo/install.sh)
warn() { echo "! $*"; }; failure() { warn "$@"; exit 1; }
data=$HOME/.local/share phone=gsconnect@andyholmes.github.io work=$(mktemp -d) extensions=(); phone_ports=$data/bonpland/phone-ports
shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1); mkdir -p "$data/bonpland"
add_phone; echo "${extensions[@]}"
grep -A8 'Plugin.Clipboard"' "$data/gnome-shell/extensions/$phone"/schemas/*.xml
gsettings set org.gnome.shell enabled-extensions "['$phone']"
bash /repo/test/phone.sh
