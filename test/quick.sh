#!/usr/bin/env bash
# TEMPORARY: only the shortcuts and the templates, without the themes.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  . /etc/os-release; [[ $ID == debian ]] && more=() || more=(ubuntu-settings gnome-shell-extension-ubuntu-dock yaru-theme-gnome-shell)
  apt-get install -y -qq --no-install-recommends sudo systemd-sysv libpam-systemd dbus-user-session gnome-shell gnome-settings-daemon libgl1-mesa-dri libegl1 xwayland nautilus dconf-cli python3-gi gir1.2-gtk-4.0 libglib2.0-bin libglib2.0-dev-bin librsvg2-common xdg-user-dirs adwaita-icon-theme curl unzip ca-certificates procps "${more[@]}" >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester; exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$0"
fi
sed '$d' /repo/install.sh > ~/parts.sh; source ~/parts.sh
warn() { echo "! $*"; }
shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1) data=$HOME/.local/share work=$(mktemp -d) source=/repo extensions=()
mine=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/
gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "['$mine']"
for pair in "name mine" "command mine" "binding <Shift><Super>9"; do gsettings set "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$mine" "${pair%% *}" "${pair#* }"; done
xdg-user-dirs-update
add_extension search-light@icedman.github.com icedman/search-light
add_extension kiwimenu@kemma
add_own_extension
[[ ! -d /usr/share/gnome-shell/extensions/ubuntu-dock@ubuntu.com || $shell -lt 51 ]] || extensions+=(ubuntu-dock@ubuntu.com)
settings | dconf load /
enable_extensions "${extensions[@]}"
gsettings set org.gnome.shell favorite-apps "['org.gnome.Nautilus.desktop']"
bash /repo/test/templates.sh
add_templates
[[ ! -e /usr/share/gnome-shell/modes/ubuntu.json || $shell -lt 51 ]] || export GNOME_SHELL_SESSION_MODE=ubuntu
bash /repo/test/keys.sh
