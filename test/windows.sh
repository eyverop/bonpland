#!/usr/bin/env bash
# The clipboard history (Super+V), the layouts for windows (Super+Z), their corners and the change between light and dark, on the desktop that run.sh has installed, which calls this.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gir1.2-gtk-4.0 fonts-dejavu-core </dev/null >/dev/null
# The one of Ubuntu, which ours replaces: without recommends, the containers do not bring it.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends gnome-shell-extension-ubuntu-tiling-assistant </dev/null >/dev/null 2>&1 || echo "this Ubuntu has no Tiling Assistant"
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true
mkdir -p ~/Desktop
rm -rf ~/.cache/clipboard-indicator@tudmotu.com "$XDG_RUNTIME_DIR"/clipboard-* # the snips of snip.sh are copied too
bad=0
parts=(use restart); (( $(gnome-shell --version | grep -oE '[0-9]+' | head -1) < 46 )) || parts+=(style)
for part in "${parts[@]}"; do
  gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >"/out/windows-$part.log" 2>&1 & pid=$!
  timeout 200 python3 "$here/windows.py" "$part" || bad=1
  grep -E 'JS ERROR|CRITICAL|clipboard-indicator|tilingshell|rounded-window' "/out/windows-$part.log" | sort | uniq -c | head -20 || true
  end "$pid" || bad=1
done
(( bad == 0 )) || { echo "FAIL: the clipboard, the layouts, the corners or the change of style, see above" >&2; exit 1; }
