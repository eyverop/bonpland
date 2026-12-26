#!/usr/bin/env bash
# Real captures of Ubuntu before and after, for the video and for comparing with macOS. Not part of the test.
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)
if [[ ${1:-} == setup ]]; then
  bash "$here/run.sh" setup || exit 1
  for p in ubuntu-wallpapers yaru-theme-icon yaru-theme-gtk fonts-ubuntu fonts-noto-color-emoji ubuntu-settings gnome-text-editor ptyxis gnome-calculator xdg-user-dirs adwaita-icon-theme gnome-shell-ubuntu-extensions mutter-common-bin gnome-control-center gnome-sushi loupe; do
    apt-get install -y -qq --no-install-recommends "$p" >/dev/null 2>&1 || echo "no $p"
  done
  exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/shots.sh"
fi
cd ~; xdg-user-dirs-update; echo "PS1='~ \$ '" >> .bashrc
mkdir -p Documents/{Invoices,Notes,Photos} Downloads Pictures; echo 'Lake Tahoe was first mapped as Lake Bonpland.' > Documents/notes.txt; cp /usr/share/backgrounds/*.{png,jpg,webp} Pictures/ 2>/dev/null
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
export WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=ubuntu:GNOME
call() { gdbus call --session --timeout 30 -d org.gnome.Shell -o "$1" -m "$2" "${@:3}"; }
ev() { call /org/gnome/Shell org.gnome.Shell.Eval "$1"; }
shot() { call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.Screenshot "${2:-false}" false "/out/$1.png" >/dev/null; echo "shot $1"; }
boot() {
  gnome-shell --headless --unsafe-mode --virtual-monitor 3840x2160 >"/out/$1.log" 2>&1 & shell=$!
  for _ in $(seq 40); do [[ $(ev 'Main.layoutManager._startingUp' 2>/dev/null) != *false* ]] || break; sleep 1; done
  gdctl set --layout-mode logical --logical-monitor --primary --scale 2 --monitor Meta-0 || gdctl set --logical-monitor --primary --scale 2 --monitor Meta-0 || true
  sleep 3
  ev 'global.K = global.stage.width / 1920; const C = imports.gi.Clutter; const seat = (C.get_default_backend ? C.get_default_backend() : global.stage.get_context().get_backend()).get_default_seat(); global.P = seat.create_virtual_device(C.InputDeviceType.POINTER_DEVICE); global.KB = seat.create_virtual_device(C.InputDeviceType.KEYBOARD_DEVICE); [global.K, global.stage.width].join(" ")'
  ev 'Main.overview.hide()'; sleep 4; ev 'Main.messageTray.getSources().forEach(s => s.destroy())'
}
point() { ev "global.P.notify_absolute_motion(imports.gi.GLib.get_monotonic_time(), $1*global.K, $2*global.K)" >/dev/null; }
click() { point "$1" "$2"; sleep 0.3; ev "const t=()=>imports.gi.GLib.get_monotonic_time(); global.P.notify_button(t(), ${3:-0x110}, 1); global.P.notify_button(t()+20000, ${3:-0x110}, 0)" >/dev/null; }
open() { # CLASS X Y W H COMMAND...
  "${@:6}" >/dev/null 2>&1 & local i
  for i in $(seq 25); do sleep 1; [[ $(ev "global.get_window_actors().some(a => (a.meta_window.get_wm_class() || '').toLowerCase().includes('$1'))") == *true* ]] && break; done
  sleep 2; ev "const w = global.get_window_actors().map(a => a.meta_window).filter(w => (w.get_wm_class() || '').toLowerCase().includes('$1')).pop(); if (w) { w.unmaximize?.(3); w.move_resize_frame(true, $2*global.K, $3*global.K, $4*global.K, $5*global.K); w.activate(global.get_current_time()); } String(w?.get_wm_class())"
}
closeall() { ev 'global.get_window_actors().forEach(a => a.meta_window.delete(global.get_current_time()))' >/dev/null; sleep 2; }
windows() { open nautilus 180 110 1000 640 nautilus --new-window "$HOME"; open "$term" 860 330 820 480 "${termcmd[@]}"; sleep 1; }
if command -v ptyxis >/dev/null; then term=ptyxis termcmd=(ptyxis --new-window); else term=terminal termcmd=(gnome-terminal); fi

boot before-shell
shot before-desktop; windows; shot before-windows
ev 'Main.panel.statusArea.quickSettings.menu.open()'; sleep 2; shot before-quick; ev 'Main.panel.statusArea.quickSettings.menu.close()'
ev 'Main.overview.show()'; sleep 3; shot before-overview; ev 'Main.overview.hide()'; sleep 1
closeall; kill "$shell"; wait "$shell"

bash "$here/../install.sh" </dev/null || exit 1
boot after-shell
shot after-desktop
for x in $(seq 600 40 1320); do point "$x" 1040; sleep 0.25; shot "dock-$x" true; done
point 960 500; sleep 1
windows; shot after-windows
ev 'Main.panel.statusArea.quickSettings.menu.open()'; sleep 2; shot after-quick; ev 'Main.panel.statusArea.quickSettings.menu.close()'; sleep 1
ev 'Main.panel.statusArea.dateMenu.menu.open()'; sleep 2; shot after-calendar; ev 'Main.panel.statusArea.dateMenu.menu.close()'; sleep 1
ev 'Main.overview.show()'; sleep 3; shot after-overview; ev 'Main.overview.showApps()'; sleep 3; shot after-apps; ev 'Main.overview.hide()'; sleep 2
ev "const s = Main.extensionManager.lookup('search-light@icedman.github.com').stateObj; (s._toggle_search_light ?? s.show).call(s)"; sleep 2; shot after-search
ev "const s = Main.extensionManager.lookup('search-light@icedman.github.com').stateObj; s.hide?.()"; sleep 1
ev 'imports.gi.St.Settings.get().slow_down_factor = 10'
ev "global.get_window_actors().map(a => a.meta_window).find(w => (w.get_wm_class() || '').toLowerCase().includes('nautilus')).minimize()"
for i in $(seq 10 24); do shot "lamp-$i"; done
ev 'imports.gi.St.Settings.get().slow_down_factor = 1'; sleep 2
closeall
gsettings set org.gnome.desktop.interface color-scheme prefer-light; gsettings set org.gnome.desktop.interface gtk-theme MacTahoe-Light; gsettings set org.gnome.desktop.interface icon-theme MacTahoe; sleep 2
open nautilus 180 110 1000 640 nautilus --new-window "$HOME/Documents"; open texteditor 760 300 900 560 gnome-text-editor "$HOME/Documents/notes.txt"; sleep 1; shot light-windows
closeall; open control 420 140 1080 760 gnome-control-center; shot light-settings
closeall; shot light-desktop
click 960 400 0x111; sleep 1; shot light-menu
gsettings list-recursively org.gnome.desktop.wm.preferences; gsettings list-recursively org.gnome.desktop.interface | grep -E 'font|clock|hot'
kill "$shell"; exit 0
