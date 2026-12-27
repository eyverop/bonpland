#!/usr/bin/env bash
# The snipping bar on the desktop that run.sh has installed, which calls this: with one monitor, a dense one, and two.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
failure() { echo "FAIL: $*" >&2; exit 1; }

shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1)
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends python3-gi gir1.2-gtk-4.0 fonts-dejavu-core pipewire wireplumber ffmpeg locales </dev/null >/dev/null
cases=("one 1 1920x1080" "dense 2 3840x2160" "two 1 1920x1080 1600x900")
if (( shell < 45 )); then
  cases=("native 1 1920x1080") # the snipping bar of GNOME itself, with the same keys
else
  sudo locale-gen es_ES.UTF-8 >/dev/null
  # shellcheck disable=SC1090
  source <(sed -n '/^add_snip()/,/^}/p' "$here/../install.sh")
  LANG=es_ES.UTF-8 add_snip
  tesseract --list-langs | grep -x spa || failure "no Spanish for a Spanish user"
  gjs -m "$here/snip-logic.js"
  systemctl --user start pipewire wireplumber
fi
mkdir -p ~/Desktop # Ubuntu has it, and its desktop icons need it
# After so many GNOME Shells in one session the portal hangs, and every GTK program, also the recorder, waits 25 seconds for it.
systemctl --user mask --runtime --now xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk 2>/dev/null || true
bad=0
for case in "${cases[@]}"; do
  read -r name scale sizes <<<"$case"; monitors=(); for size in $sizes; do monitors+=(--virtual-monitor "$size"); done
  gnome-shell --headless --unsafe-mode "${monitors[@]}" >"/out/snip-$name.log" 2>&1 & pid=$!
  timeout 300 python3 "$here/snip.py" "$name" "$scale" || bad=1
  grep -E 'JS ERROR|CRITICAL|bonpland' "/out/snip-$name.log" | sort | uniq -c | head -20 || true
  kill "$pid"; wait "$pid" || true
done
(( bad == 0 )) || failure "the snipping bar, see above"
