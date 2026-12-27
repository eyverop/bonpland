#!/usr/bin/env bash
# The snipping bar in a real GNOME Shell with only the own extension: "setup" as root in a clean container, then with systemd running.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)

if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo dconf-cli systemd-sysv libpam-systemd dbus-user-session gnome-shell gsettings-desktop-schemas libgl1-mesa-dri libegl1 \
    librsvg2-common fontconfig fonts-dejavu-core python3-gi gir1.2-gtk-4.0 pipewire wireplumber imagemagick ffmpeg locales >/dev/null
  locale-gen es_ES.UTF-8 >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
  exit
fi

if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester
  bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env LANG=es_ES.UTF-8 XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/snip.sh"
fi

shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1)
failure() { echo "FAIL: $*" >&2; exit 1; }
# shellcheck disable=SC1090
source <(sed -n '/^add_snip()/,/^}/p' "$here/../install.sh")
add_snip
tesseract --list-langs | grep -x spa || failure "no Spanish for a Spanish user"
gjs -m "$here/snip-logic.js"
extensions=~/.local/share/gnome-shell/extensions; mkdir -p "$extensions"; cp -r "$here/../extension" "$extensions/bonpland@eyverop"
gsettings set org.gnome.shell enabled-extensions "['bonpland@eyverop']"
systemctl --user start pipewire wireplumber
bad=0
# GNOME Shell with one monitor, a dense one, and two.
for case in "one 1 1920x1080" "dense 2 3840x2160" "two 1 1920x1080 1600x900"; do
  read -r name scale sizes <<<"$case"; monitors=(); for size in $sizes; do monitors+=(--virtual-monitor "$size"); done
  gnome-shell --headless --unsafe-mode "${monitors[@]}" >"/out/$name.log" 2>&1 & pid=$!
  timeout 400 python3 "$here/snip.py" "$name" "$scale" || bad=1
  grep -E 'JS ERROR|CRITICAL|bonpland' "/out/$name.log" | sort | uniq -c | head -20 || true
  kill "$pid"; wait "$pid" || true
done
(( bad == 0 )) || failure "see above"
echo "OK $(gnome-shell --version)"
