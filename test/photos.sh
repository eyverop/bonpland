#!/usr/bin/env bash
# Photos, from the menu of Files to every tool, on the desktop that run.sh has installed, which calls this.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
dir=/usr/local/share/bonpland-photos
cmp "$dir/index.html" "$here/../photos/index.html"
# vm-check verifies the guest binary against the public or local manifest.
[[ ${1:-} == vm ]] || cmp "$dir/bonpland-photos" "$here/../dist/bonpland-photos-x86_64"
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gir1.2-gtk-4.0 gir1.2-gdkpixbuf-2.0 gir1.2-atspi-2.0 at-spi2-core nautilus fonts-dejavu-core </dev/null >/dev/null
sudo install -m 755 "$here/../dist/bonpland-photos-test" "$dir/bonpland-photos-test"
if [[ ${1:-} == vm ]]; then
  gnome-extensions enable photos-test@localhost
  trap 'gnome-extensions disable photos-test@localhost' EXIT
  export BONPLAND_VM=1
  bad=0
  for scheme in default prefer-dark; do
    gsettings set org.gnome.desktop.interface color-scheme "$scheme"
    sleep 5
    export PHOTO_SCHEME=$scheme
    timeout 120 python3 -u "$here/control.py" || bad=1
    timeout 300 python3 -u "$here/photos.py" files || bad=1
    timeout 540 python3 -u "$here/photos.py" models en_US.UTF-8 "$scheme" || bad=1
  done
  exit "$bad"
fi
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/photos-shell.log 2>&1 & pid=$!
bad=0
timeout 200 python3 "$here/photos.py" files || bad=1
timeout 300 python3 "$here/photos.py" tools en_US.UTF-8 default || bad=1
timeout 300 python3 "$here/photos.py" tools es_ES.UTF-8 prefer-dark || bad=1
if grep -qx 'VERSION_ID="26.04"' /etc/os-release; then # the models are 170 MB: once is enough
  timeout 600 python3 "$here/photos.py" models en_US.UTF-8 default || bad=1
fi
gsettings set org.gnome.desktop.interface color-scheme default
grep -E 'JS ERROR' /out/photos-shell.log | sort | uniq -c | head || true
end "$pid" || bad=1
(( bad == 0 )) || { echo "FAIL: Photos, see above" >&2; exit 1; }
