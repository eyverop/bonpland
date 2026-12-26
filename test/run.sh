#!/usr/bin/env bash
# Runs inside a clean ubuntu:XX.XX container as root: installs, boots a real GNOME Shell and checks it.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)

if [[ $EUID == 0 ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo ca-certificates curl dbus dbus-user-session gnome-shell \
    gnome-shell-extension-ubuntu-dock gsettings-desktop-schemas libgl1-mesa-dri libegl1 fontconfig nautilus >/dev/null
  curl -fsSL https://packages.mozilla.org/apt/repo-signing-key.gpg -o /etc/apt/keyrings/mozilla.asc
  echo "deb [signed-by=/etc/apt/keyrings/mozilla.asc] https://packages.mozilla.org/apt mozilla main" > /etc/apt/sources.list.d/mozilla.list
  printf 'Package: firefox*\nPin: origin packages.mozilla.org\nPin-Priority: 1000\n' > /etc/apt/preferences.d/mozilla
  apt-get update -qq; apt-get install -y -qq --no-install-recommends firefox >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
  mkdir -p /run/dbus /run/user/1000 /out; chown tester /run/user/1000 /out; chmod 700 /run/user/1000
  dbus-daemon --system --fork
  exec sudo -u tester -H env XDG_RUNTIME_DIR=/run/user/1000 dbus-run-session bash "$here/run.sh"
fi

fail() { echo "FAIL: $*" >&2; exit 1; }
# The user's own things must survive.
gsettings set org.gnome.shell enabled-extensions "['mine@example.com']"
mkdir -p ~/.mozilla/firefox/abc.default/chrome; echo 'user_pref("mine", 1);' > ~/.mozilla/firefox/abc.default/user.js

SECONDS=0; cat "$here/../install.sh" | bash; echo "installed in ${SECONDS}s"

grep -q mine ~/.local/share/bonpland/backup-*/firefox/abc.default/user.js || fail "user.js was not backed up"
grep -q legacyUserProfileCustomizations ~/.mozilla/firefox/abc.default/user.js || fail "Firefox theme missing"
[[ $(gsettings get org.gnome.shell enabled-extensions) == *mine@example.com* ]] || fail "user extensions lost"
for f in ~/.themes/MacTahoe-{Light-green/gnome-shell,Dark-solid-pink/gtk-3.0} ~/.config/gtk-4.0/gtk.css \
  ~/.local/share/icons/MacTahoe{-dark/index.theme,/cursors} ~/.local/share/backgrounds/MacTahoe/MacTahoe-{day,night}.jpeg; do
  [[ -e $f ]] || fail "$f missing"
done
fc-list | grep -q 'SF Pro Display' || fail "font missing"
# Every key we write must exist in the installed extension with a value it accepts.
for name in dash2dock-lite@icedman.github.com:dash2dock-lite search-light@icedman.github.com:search-light; do
  dir=~/.local/share/gnome-shell/extensions/${name%:*}/schemas id=org.gnome.shell.extensions.${name#*:}
  [[ -d $dir ]] || continue
  while IFS='=' read -r key value; do
    got=$(gsettings --schemadir "$dir" get "$id" "$key") || fail "$id has no $key"
    python3 -c 'import sys; a,b=map(lambda s: eval(s.replace("true","True").replace("false","False")),sys.argv[1:]); sys.exit(a!=b)' "$value" "$got" || fail "$id $key: $value became $got"
  done < <(dconf dump "/org/gnome/shell/extensions/${name#*:}/" | grep '=')
done

[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/shell.log 2>&1 &
call() { gdbus call --session --timeout 20 -d org.gnome.Shell -o "$1" -m "$2" "${@:3}"; }
for _ in $(seq 60); do call /org/gnome/Shell org.gnome.Shell.Eval 'Main.layoutManager._startingUp' 2>/dev/null | grep -q false && break; sleep 1; done
call /org/gnome/Shell org.gnome.Shell.Eval 'Main.overview.hide()' || { tail -40 /out/shell.log; fail "GNOME Shell did not start"; }
sleep 6
call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.Screenshot false false /out/desktop.png || true

bad=0
for dir in ~/.local/share/gnome-shell/extensions/*/; do
  uuid=$(basename "$dir"); state=$(gnome-extensions info "$uuid" | sed -n 's/.*State: //p')
  echo "$uuid: $state"; [[ $state == ENABLED || $state == ACTIVE ]] || bad=1
done
grep -iE 'JS ERROR|error in extension' /out/shell.log | sort | uniq -c | head -20 || true
(( bad == 0 )) || fail "some extension did not load"
echo "OK $(gnome-shell --version)"
