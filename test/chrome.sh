#!/usr/bin/env bash
# Google Chrome on a clean system, run as root in a container: installed from Google's signed repository, made the default
# browser, updated without undoing what the user chose, and restored.
set -Eeuo pipefail
trap 'echo "FAIL: line $LINENO"' ERR
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends sudo curl ca-certificates openssl python3-gi gir1.2-glib-2.0 libgdk-pixbuf-2.0-0 desktop-file-utils shared-mime-info >/dev/null
useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
cat > /usr/share/applications/other.desktop <<'D'
[Desktop Entry]
Type=Application
Name=Other
Exec=true %u
MimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;application/xhtml+xml;
D
update-desktop-database
cat > /tmp/steps.sh <<'S'
set -Eeuo pipefail
trap 'echo "FAIL: step at line $LINENO"' ERR
default() { python3 -c "from gi.repository import Gio; a = Gio.AppInfo.get_default_for_type('x-scheme-handler/https', False); print(a and a.get_id())"; }
choose() { python3 -c "from gi.repository import Gio; Gio.DesktopAppInfo.new('$1').set_as_default_for_type('x-scheme-handler/https')"; }
theme=~/.themes/MacTahoe-Light/gtk-3.0; mkdir -p "$theme"; echo 'button { color: red; }' > "$theme/gtk.css"; cp "$theme/gtk.css" /tmp/before.css
choose other.desktop
install -D -m 755 /repo/dist/bonpland-setup-x86_64 ~/.local/share/bonpland/bonpland-setup
run() { bash /repo/chrome/install.sh "$1"; }
run install
google-chrome-stable --version
[[ $(default) == google-chrome.desktop ]]; grep -q 'window.chromium' "$theme/gtk.css"
[[ $(dpkg-query -W -f '${Status}' google-chrome-stable) == 'install ok installed' ]]
python3 /repo/test/chrome.py
run install # twice leaves one block
[[ $(grep -c 'Golden Gate for Chromium' "$theme/gtk.css") == 1 ]]
choose other.desktop; run update; [[ $(default) == other.desktop ]] # an update respects the choice
choose google-chrome.desktop
bash ~/.local/share/bonpland/chrome/restore.sh
[[ $(default) == other.desktop ]]; cmp "$theme/gtk.css" /tmp/before.css
[[ ! -e /usr/local/share/bonpland-chrome && -z $(ls -A /usr/share/google-chrome/extensions 2>/dev/null) && ! -e /opt/google/chrome/initial_preferences ]]
sudo apt-get update -qq # what Chrome leaves for its own updates works
S
sudo -u tester -H bash /tmp/steps.sh
echo "OK chrome on $(. /etc/os-release; echo "$PRETTY_NAME")"
