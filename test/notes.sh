#!/usr/bin/env bash
# Notes in a real GNOME Shell without the rest of bonpland: "setup" as root in a clean container, then with systemd running.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)
if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo dconf-cli systemd-sysv libpam-systemd dbus-user-session gnome-shell gsettings-desktop-schemas libgl1-mesa-dri libegl1 \
    librsvg2-common fontconfig fonts-dejavu-core fonts-noto-cjk python3-gi gir1.2-gtk-4.0 procps >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
  exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester
  bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/notes.sh"
fi
failure() { echo "FAIL: $*" >&2; exit 1; }
# shellcheck disable=SC1090
source <(sed -n '/^  notes_/p; /^add_notes()/,/^}/p' "$here/../install.sh")
source=$here/.. add_notes
gsettings set org.gnome.desktop.interface enable-hot-corners false
gsettings set org.gnome.desktop.wm.preferences button-layout 'close,minimize,maximize:'
gnome-shell --headless --unsafe-mode --virtual-monitor 1440x900 >/out/shell.log 2>&1 & pid=$!
eval_() { gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.gnome.Shell.Eval "$1" 2>/dev/null; }
for _ in $(seq 40); do [[ $(eval_ 'Main.layoutManager._startingUp') != *false* ]] || break; sleep 1; done
sleep 3; eval_ 'Main.overview.hide()'; sleep 2
bad=0
timeout 300 python3 "$here/notes.py" outside || bad=1
timeout 200 python3 "$here/notes.py" inside en_US.UTF-8 default || bad=1
timeout 200 python3 "$here/notes.py" inside es_ES.UTF-8 prefer-dark || bad=1
timeout 200 python3 "$here/notes.py" inside zh_CN.UTF-8 default || bad=1
sort /out/notes.log | uniq -c | sort -rn | head -20
kill "$pid"
(( bad == 0 )) || failure "see above"
echo "OK $(gnome-shell --version)"
