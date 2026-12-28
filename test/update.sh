#!/usr/bin/env bash
# --update over the version published before it existed, in the container of run.sh: what the user changed must stay.
set -Eeuo pipefail
export BONPLAND_SKIP_CHROME=1
here=$(cd "$(dirname "$0")" && pwd)
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester
  bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/update.sh"
fi
fail() { echo "FAIL: $*" >&2; exit 1; }
same() { [[ $2 == "$3" ]] || fail "$1: $2 instead of $3"; }
extensions=~/.local/share/gnome-shell/extensions last=~/.local/share/bonpland/last profile=~/.mozilla/firefox/abc.default
mkdir -p "$profile"
xdg-user-dirs-update # as the first login does
# run.sh already builds the theme. Here its files only have to exist.
mkdir ~/fast; printf '#!/bin/bash\n: > "${@: -1}"\n' > ~/fast/sassc; chmod +x ~/fast/sassc; PATH=~/fast:$PATH

if nothing=$(bash "$here/../install.sh" --update 2>&1); then fail "it updates what was never installed"; fi
[[ $nothing == *"run the install line first"* ]] || fail "$nothing"
SECONDS=0; curl -fsSL --retry 5 --retry-all-errors https://raw.githubusercontent.com/eyverop/bonpland/25690e0/install.sh | bash; echo "old version installed in ${SECONDS}s"

# Seed the published Python database format before updating. Preserve the draft and attachment too.
python3 - "$here/../notes" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from store import Store
store = Store(Path.home() / '.local/share/bonpland-notes')
picture = store.do_attach('old.png', data='iVBORw0KGgo=')
note = store.do_create(blocks=[{'style': 'title', 'runs': [{'text': 'Before updating'}]}, {'style': 'image', 'file': picture['id']}])
store.do_session({'active': note['identifier']})
Path('/tmp/old.txt').write_text('unchanged')
store.do_file_open('old', '/tmp/old.txt')
store.do_file_draft('old', 'not yet saved')
store.db.close()
PY
notes_data=$HOME/.local/share/bonpland-notes
snapshot_notes() { (cd "$notes_data" && find . -type f -exec sha256sum {} + | sort); }
before_notes=$(snapshot_notes)

interface() { gsettings "$1" org.gnome.desktop.interface "${@:2}"; }
interface set color-scheme default; interface set accent-color green 2>/dev/null || true; interface reset monospace-font-name
for _ in $(seq 20); do [[ $(interface get gtk-theme) != *Light* ]] || break; sleep 0.5; done
interface set gtk-theme MacTahoe-Light-green
gsettings set org.gnome.shell favorite-apps "['mine.desktop']"
gsettings set org.gnome.shell disabled-extensions "['blur-my-shell@aunetx']"
gsettings set org.gnome.shell enabled-extensions "$(gsettings get org.gnome.shell enabled-extensions | sed "s/'blur-my-shell@aunetx', //; s/]/, 'mine@example.com']/")"
dconf write /org/gnome/shell/extensions/dash2dock-lite/border-radius 3.0
rm -rf "$extensions/compiz-alike-magic-lamp-effect@hermes83.github.com"
echo 'user_pref("mine", 1);' >> "$profile/user.js"; echo '/* mine */' >> "$profile/chrome/customChrome.css"
media=org.gnome.settings-daemon.plugins.media-keys
gsettings set $media custom-keybindings "['/mine/']"
before=$(gsettings get org.gnome.shell enabled-extensions) mono=$(interface get monospace-font-name)

# A version with other values: one that the user left alone and one that the user changed.
sed 's/^edge-distance=0.66$/edge-distance=0.5/; s/^border-radius=8.0$/border-radius=9.0/' "$here/../install.sh" > /tmp/new.sh
SECONDS=0; BONPLAND_SOURCE=$here/.. bash /tmp/new.sh --update; echo "updated in ${SECONDS}s"

same "notes after updating" "$(snapshot_notes)" "$before_notes"
cmp /usr/local/share/bonpland-notes/bonpland-notes "$here/../dist/bonpland-notes-x86_64"
same "style" "$(interface get color-scheme)" "'default'"
same "theme" "$(interface get gtk-theme)" "'MacTahoe-Light-green'"
same "a key that went back to its default" "$(interface get monospace-font-name)" "$mono"
same "dock" "$(gsettings get org.gnome.shell favorite-apps)" "['mine.desktop']"
same "border of the dock" "$(dconf read /org/gnome/shell/extensions/dash2dock-lite/border-radius)" 3.0
same "a value of the new version" "$(dconf read /org/gnome/shell/extensions/dash2dock-lite/edge-distance)" 0.5
now=$(gsettings get org.gnome.shell enabled-extensions)
[[ $now == "${before%]}"* && $now != *blur-my-shell* ]] || fail "extensions: $before became $now"
[[ ! -e $extensions/compiz-alike-magic-lamp-effect@hermes83.github.com ]] || fail "an extension that the user removed is back"
! grep -q 'Sidebars of glass' ~/.config/gtk-4.0/gtk-Light.css || fail "see-through sidebars with nothing to blur them"
grep -q '"mine"' "$profile/user.js" || fail "the preferences of Firefox are lost"
grep -q mine "$profile/chrome/customChrome.css" || fail "the own style of Firefox is lost"
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) < 45 )) || cmp "$here/../extension/snip.js" "$extensions/bonpland@eyverop/snip.js" || fail "the own extension is not the new one"
grep -q '^edge-distance=0.5$' "$last/settings.ini" && grep -q compiz-alike "$last/extensions" || fail "it does not remember what it did"
# The shortcuts of the version that brings them, next to the one of the user.
same "the application switcher" "$(gsettings get org.gnome.desktop.wm.keybindings switch-applications)" "['<Alt>Tab']"
[[ $(gsettings get $media custom-keybindings) == "['/mine/', "*bonpland-monitor*bonpland-emoji*bonpland-accessibility* ]] || fail "shortcuts: $(gsettings get $media custom-keybindings)"
templates=$(xdg-user-dir TEMPLATES); [[ -e "$templates/Text Document.txt" ]] || fail "no templates: $(ls "$templates")"
for name in CoverflowAltTab@palatis.blogspot.com clipboard-indicator@tudmotu.com tilingshell@ferrarodomenico.com gsconnect@andyholmes.github.io; do [[ $now == *"$name"* ]] || fail "$name is not in $now"; done
wheel=bonpland-scroll.service
grep -q autoScroll "$profile/user.js" || fail "Firefox does not scroll with the wheel button"
# The next update leaves out the ones that the user removed.
gsettings set $media custom-keybindings "['/mine/']"; rm "$templates/Text Document.txt"
sed -i /autoScroll/d "$profile/user.js"
printf '[Desktop Entry]\nType=Application\nName=mine\nExec=true\nMimeType=text/plain;\n' > ~/.local/share/applications/mine-text.desktop
gio mime text/plain mine-text.desktop >/dev/null
command -v vlc >/dev/null || fail "the update does not bring VLC"
sudo apt-get remove -y -qq vlc vlc-bin >/dev/null
rm -rf "$extensions/gsconnect@andyholmes.github.io"
gsettings set org.gnome.shell enabled-extensions "['clipboard-indicator@tudmotu.com', 'tiling-assistant@ubuntu.com', 'CoverflowAltTab@palatis.blogspot.com']"; gsettings set org.gnome.shell disabled-extensions "['tilingshell@ferrarodomenico.com']"
dconf write /org/gnome/shell/extensions/clipboard-indicator/history-size 50
[[ ! -e /etc/systemd/system/$wheel ]] || sudo systemctl disable --now $wheel
old_files=~/.local/share/nautilus-python/extensions/bonpland-files.py # what the module of Files replaces
mkdir -p "${old_files%/*}"; touch "$old_files"
SECONDS=0; BONPLAND_SOURCE=$here/.. bash /tmp/new.sh --update; echo "updated again in ${SECONDS}s"
same "shortcuts that the user removed" "$(gsettings get $media custom-keybindings)" "['/mine/']"
same "extensions that the user chose" "$(gsettings get org.gnome.shell enabled-extensions)" "['clipboard-indicator@tudmotu.com', 'tiling-assistant@ubuntu.com', 'CoverflowAltTab@palatis.blogspot.com']"
same "the length of the history" "$(dconf read /org/gnome/shell/extensions/clipboard-indicator/history-size)" 50
[[ ! -e $extensions/gsconnect@andyholmes.github.io ]] || fail "GSConnect is back"
[[ ! -e "$templates/Text Document.txt" ]] || fail "a template that the user removed is back"
(( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) < 45 )) || [[ ! -e $old_files && -e ~/.local/share/bonpland/files-enabled ]] || fail "Files keeps the extension in Python"
! grep -q autoScroll "$profile/user.js" || fail "the wheel is back in Firefox"
[[ $(LC_ALL=C gio mime text/plain) == *mine-text.desktop* ]] || fail "text is back in Notes"
! command -v vlc >/dev/null || fail "VLC is back"
! systemctl is-enabled -q $wheel 2>/dev/null && ! systemctl is-active -q $wheel || fail "the service of the wheel is back"
bash "$here/../install.sh" --restore
same "notes after restoring" "$(snapshot_notes)" "$before_notes"
[[ ! -e $last ]] || fail "it remembers an install that is gone"
echo "OK updated on $(gnome-shell --version)"
