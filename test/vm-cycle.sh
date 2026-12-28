#!/bin/bash
# Inside the disposable Debian guest only. Everything under ~/.vm survives a reboot.
set -Eeuo pipefail
theme=/usr/share/gnome-shell/gnome-shell-theme.gresource
stock=$theme.bonpland-stock
state=$HOME/.vm
settings() {
  gsettings get org.gnome.desktop.notifications show-in-lock-screen
  gsettings get org.gnome.desktop.screensaver lock-enabled
  gsettings get org.gnome.desktop.screensaver lock-delay
  gsettings get org.gnome.desktop.session idle-delay
  sha256sum /etc/pam.d/gdm-password
}
original() {
  [[ $(dpkg-divert --truename "$theme") == "$theme" && ! -e $stock ]]
  cmp "$state/original" "$theme"
}
themed() {
  [[ $(dpkg-divert --truename "$theme") == "$stock" ]]
  cmp "$state/original" "$stock"
  cmp <(gresource extract "$theme" /org/gnome/shell/theme/bonpland-login.jpg) wallpaper/bonpland-dark.jpg
  for css in gnome-shell-dark.css gnome-shell-light.css; do
    gresource extract "$theme" "/org/gnome/shell/theme/$css" | grep -F bonpland-login.jpg
  done
  diff -u "$state/settings" <(settings)
}
case $1 in
  before)
    mkdir "$state"
    cp "$theme" "$state/original"
    settings > "$state/settings"
    original
    ;;
  fault)
    # Fail at the last rename, after recording the diversion. The original must
    # still be in place when the fault fires, and the installer must clean up.
    sed '$d' install.sh > "$state/functions"
    (
      # shellcheck disable=SC1090
      source "$state/functions"
      work=$(mktemp -d)
      export work source=$PWD shell=48 debian_theme=$theme debian_stock=$stock
      failed=
      failure() { echo "Expected failure: $*"; failed=1; }
      die() { echo "$*" >&2; exit 1; }
      sudo() {
        if [[ $1 == mv && ${!#} == "$theme" && ! -e $state/injected ]]; then
          cmp "$state/original" "$theme" || exit 1
          touch "$state/injected"
          return 1
        fi
        command sudo "$@"
      }
      install_login_theme
      [[ $failed && -e $state/injected ]]
    )
    original
    ;;
  busy)
    # As PackageKit does after a start: the lists for 20 seconds and the packages for 40.
    cat > "$state/busy.py" <<'PY'
import fcntl
import time
held = [open('/var/lib/' + name, 'a') for name in ('dpkg/lock-frontend', 'apt/lists/lock')]
for lock in held:
    fcntl.lockf(lock, fcntl.LOCK_EX)
open('/run/busy', 'w').close()
time.sleep(20)
held.pop().close()
time.sleep(20)
PY
    sudo systemd-run --quiet --collect python3 "$state/busy.py"
    timeout 200 bash -c 'until [[ -e /run/busy ]]; do sleep 0.2; done'
    ;;
  installed) themed ;;
  package)
    themed
    sudo DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install --reinstall -y -qq gnome-shell-common </dev/null
    themed
    ;;
  update)
    BONPLAND_SOURCE=$PWD bash install.sh --update |& tee "$state/update.log"
    if grep -F 'Something above failed' "$state/update.log"; then exit 1; fi
    themed
    ;;
  restore)
    bash install.sh --restore
    original
    diff -u "$state/settings" <(settings)
    ;;
  restored)
    original
    diff -u "$state/settings" <(settings)
    [[ $(gsettings get org.gnome.shell enabled-extensions) != *bonpland* ]]
    ;;
  *) exit 2 ;;
esac
echo "PASS Debian GDM $1"
