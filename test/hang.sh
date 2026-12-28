#!/usr/bin/env bash
# Temporary: starts GNOME Shell with the extensions again and again until it stops answering, and shows where.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
. "$here/end.sh"
export LANG=C.UTF-8 XDG_CURRENT_DESKTOP=ubuntu:GNOME XDG_SESSION_TYPE=wayland
ask() { gdbus call --session --timeout 15 -d org.gnome.Shell -o /org/gnome/Shell -m org.gnome.Shell.Eval "$1" 2>&1; }
ok=0 mid=0 last=0
while (( SECONDS < 420 )); do
  gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/hang-shell.log 2>&1 & pid=$!
  for _ in $(seq 60); do [[ $(ask 'Main.layoutManager._startingUp') == *false* ]] && break; sleep 0.5; done
  stuck=
  for _ in $(seq 20); do [[ $(ask '1+1') == *2* ]] || { stuck=1; break; }; sleep 0.5; done
  if [[ $stuck ]]; then echo "HANG in the middle"; ((mid++)); fi
  s=$SECONDS; end "$pid"; (( SECONDS - s < 15 )) && ((ok++)) || { [[ $stuck ]] || ((last++)); }
done
echo "RESULT ok $ok, middle $mid, end $last"
