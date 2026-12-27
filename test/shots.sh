#!/usr/bin/env bash
# Real captures of Ubuntu before and after, for the video and for comparing with macOS. Not part of the test.
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)
if [[ ${1:-} == setup ]]; then
  bash "$here/run.sh" setup || exit 1
  for p in ubuntu-wallpapers yaru-theme-icon yaru-theme-gtk fonts-ubuntu fonts-noto-color-emoji ubuntu-settings gnome-text-editor ptyxis gnome-calculator xdg-user-dirs adwaita-icon-theme gnome-shell-ubuntu-extensions mutter-common-bin gnome-control-center gnome-sushi loupe gir1.2-adw-1 xdg-desktop-portal-gnome; do
    apt-get install -y -qq --no-install-recommends "$p" >/dev/null 2>&1 || echo "no $p"
  done
  exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER PHASE="$PHASE" XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/shots.sh"
fi
cd ~; xdg-user-dirs-update; echo "PS1='~ \$ '" >> .bashrc
mkdir -p Documents/{Invoices,Notes,Photos} Downloads Pictures; echo 'Lake Tahoe was first mapped as Lake Bonpland.' > Documents/notes.txt; cp /usr/share/backgrounds/*.{png,jpg,webp} Pictures/ 2>/dev/null
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
export WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=ubuntu:GNOME
dbus-update-activation-environment --systemd XDG_CURRENT_DESKTOP WAYLAND_DISPLAY
# Portals only start inside a graphical session, which a real login has and this container does not.
mkdir -p ~/.config/systemd/user; printf '[Unit]\nBindsTo=graphical-session.target\nBefore=graphical-session.target\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/true\n' > ~/.config/systemd/user/capture-session.service
session() { systemctl --user daemon-reload; systemctl --user reset-failed; systemctl --user stop 'xdg-desktop-portal*'; systemctl --user start capture-session; systemctl --user is-active graphical-session.target; }
gsettings set org.gnome.desktop.interface clock-show-weekday true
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
click() { point "$1" "$2"; sleep 0.3; ev "const t=()=>imports.gi.GLib.get_monotonic_time(); global.P.notify_button(t(), ${3:-1}, 1); global.P.notify_button(t()+20000, ${3:-1}, 0)" >/dev/null; }
open() { # CLASS X Y W H COMMAND...
  "${@:6}" >/dev/null 2>&1 & local i
  for i in $(seq 60); do sleep 1; [[ $(ev "global.get_window_actors().some(a => (a.meta_window.get_wm_class() || '').toLowerCase().includes('$1'))") == *"'true'"* ]] && break; done
  sleep 4; ev "const w = global.get_window_actors().map(a => a.meta_window).filter(w => (w.get_wm_class() || '').toLowerCase().includes('$1')).pop(); if (w) { w.unmaximize?.(3); w.move_resize_frame(true, $2*global.K, $3*global.K, $4*global.K, $5*global.K); w.activate(global.get_current_time()); } String(w?.get_wm_class())"
}
closeall() { ev 'global.get_window_actors().forEach(a => a.meta_window.delete(global.get_current_time()))' >/dev/null; sleep 2; }
windows() { open nautilus 180 110 1000 640 nautilus --new-window "$HOME"; open "$term" 860 330 820 480 "${termcmd[@]}"; sleep 1; }
if command -v ptyxis >/dev/null; then term=ptyxis termcmd=(ptyxis --new-window); else term=terminal termcmd=(gnome-terminal); fi

key() { ev "const t=()=>imports.gi.GLib.get_monotonic_time(); global.KB.notify_keyval(t(), $1, $2)" >/dev/null; }
menu() { ev "Main.panel.statusArea.$1.menu.$2()" >/dev/null; sleep 2; }
search="Main.extensionManager.lookup('search-light@icedman.github.com').stateObj"

scheme() { gsettings get org.gnome.desktop.interface color-scheme; timeout 20 gdbus call --session -d org.freedesktop.portal.Desktop -o /org/freedesktop/portal/desktop -m org.freedesktop.portal.Settings.Read org.freedesktop.appearance color-scheme; timeout 20 python3 -c "
import gi; gi.require_version('Adw','1'); from gi.repository import Adw,Gtk
Adw.init(); print('adw dark:', Adw.StyleManager.get_default().get_dark(), Gtk.Settings.get_default().find_property('gtk-interface-color-scheme') and Gtk.Settings.get_default().props.gtk_interface_color_scheme)"; ps aux | grep -E "[x]dg-desktop-portal" | awk '{print $11}'; }
if [[ $PHASE == control-* ]]; then # does the portal answer without this change?
  [[ $PHASE != control-main ]] || curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
  boot shell; date +%T; scheme; date +%T; windows; date +%T; shot windows; scheme
  journalctl --user --no-pager -n 400 | grep -iE "portal|timed out|failed" | cut -c1-200 | tail -30
  kill "$shell"; exit 0
fi
if [[ $PHASE == before ]]; then
  boot shell; shot desktop; windows; shot windows; menu quickSettings open; shot quick; menu quickSettings close
  kill "$shell"; exit 0
fi

bash "$here/../install.sh" </dev/null || exit 1

if [[ $PHASE == proposal ]]; then # what would bring it closer to macOS
  ext=~/.local/share/gnome-shell/extensions
  for u in kiwi@kemma kiwimenu@kemma global-menu@unmade.space; do
    curl -fsSL --retry 5 -o "/tmp/$u.zip" "https://extensions.gnome.org/download-extension/$u.shell-extension.zip?shell_version=50"
    mkdir -p "$ext/$u"; unzip -qo "/tmp/$u.zip" -d "$ext/$u"; [[ ! -d $ext/$u/schemas ]] || glib-compile-schemas "$ext/$u/schemas"
  done
  k() { gsettings --schemadir "$ext/kiwi@kemma/schemas" set org.gnome.shell.extensions.kiwi "$1" "$2" || true; }
  for x in panel-styling popup-menu-styling dock-styling dock-blur minimize-to-dock downloads-in-dock enable-app-window-buttons overview-wallpaper-background show-window-subtitle show-window-title-icon transparent-move; do k "$x" false; done
  k hide-activities-button true; k move-calendar-right true; k battery-percentage true
  gsettings set org.gnome.shell enabled-extensions "$(gsettings get org.gnome.shell enabled-extensions | sed "s/]$/, 'kiwi@kemma', 'kiwimenu@kemma']/")"
  gsettings set org.gnome.desktop.wm.preferences button-layout 'close,minimize,maximize:'
  gsettings set org.gnome.desktop.interface accent-color blue
  gsettings set org.gnome.desktop.interface font-antialiasing grayscale; gsettings set org.gnome.desktop.interface font-hinting none
  dconf write /org/gnome/shell/extensions/ding/show-home false; dconf write /org/gnome/shell/extensions/ding/start-corner "'top-right'"
  dconf write /org/gnome/shell/extensions/dash2dock-lite/apps-icon true
  boot shell; ev 'Main.extensionManager.getUuids().map(u => u + "=" + Main.extensionManager.lookup(u).state).join(" ")'
  shot desktop; windows
  profile=$(gsettings get org.gnome.Ptyxis default-profile-uuid | tr -d "'"); gsettings set "org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/$profile/" palette gnome; gsettings set "org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/$profile/" opacity 0.88; sleep 2
  shot windows; menu quickSettings open; shot quick; menu quickSettings close; menu dateMenu open; shot calendar; menu dateMenu close
  click 16 10; sleep 2; shot corner; click 960 1000; sleep 1
  ev "Main.extensionManager.enableExtension('global-menu@unmade.space')"; sleep 4; shot globalmenu
  grep -iE 'JS ERROR|error in ext' /out/shell.log | sort | uniq -c | head -20
  kill "$shell"; exit 0
fi

if [[ $PHASE == macos ]]; then
  mkdir -p ~/Desktop
  boot shell; session; date +%T; scheme; date +%T; ev 'Main.extensionManager.getUuids().map(u => u + "=" + Main.extensionManager.lookup(u).state).join(" ")'
  shot desktop; windows; shot windows
  for a in kiwimenu dateMenu quickSettings; do
    i=$(ev "Object.keys(Main.panel.statusArea).find(k => k.toLowerCase().includes('$a'.toLowerCase()))"); i=$(tr -d "(\"') " <<<"${i#*,}"); echo "menu $a: $i"
    ev "Main.panel.statusArea['$i'].menu.open()" >/dev/null; sleep 2; shot "menu-$a"; ev "Main.panel.statusArea['$i'].menu.close()" >/dev/null; sleep 1
  done
  ev 'Object.keys(Main.panel.statusArea).join(" ")'
  ev "global.get_window_actors().map(a => a.meta_window).find(w => (w.get_wm_class() || '').toLowerCase().includes('nautilus')).activate(global.get_current_time())"; sleep 2; shot files
  ev 'Main.panel._leftBox.get_children().map(c => [c.get_transformed_position()[0], c.width, c.visible].join(",")).join(" ")'
  click 130 12; sleep 2; shot menu-app; key 0xff1b 1; key 0xff1b 0; sleep 1
  notify=$(gdbus call --session -d org.freedesktop.Notifications -o /org/freedesktop/Notifications -m org.freedesktop.Notifications.Notify Terminal 0 utilities-terminal "Bonpland" "The install has finished." '[]' '{}' 5000); echo "$notify"; sleep 1.5; shot notification; sleep 5
  scheme; gsettings set org.gnome.desktop.interface color-scheme default; sleep 5; scheme; shot light-live
  closeall; pgrep -a nautilus; pkill nautilus; sleep 3; echo "still: $(pgrep -a nautilus)"; ls -la ~/.config/gtk-4.0; grep -m3 -E 'define-color window_(bg|fg)_color' ~/.config/gtk-4.0/gtk.css; systemctl --user status bonpland-style --no-pager | head -12
  windows; shot light; ev "Main.panel.statusArea.quickSettings.menu.open()" >/dev/null; sleep 2; shot light-quick
  journalctl --user --no-pager -n 600 | grep -iE "portal|timed out|failed" | cut -c1-200 | tail -30
  grep -iE 'JS ERROR|error in ext|-WARNING' /out/shell.log | sort | uniq -c | sort -rn | head -20
  kill "$shell"; exit 0
fi

if [[ $PHASE == dock ]]; then
  boot shell
  for x in $(seq 540 10 1380); do point "$x" 1048; sleep 0.15; shot "dock-$(printf %04d "$x")" >/dev/null; done
  kill "$shell"
  python3 - <<'PY2'
import glob, os, gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf
for f in sorted(glob.glob('/out/dock-*.png')):
    p = GdkPixbuf.Pixbuf.new_from_file(f)
    p.new_subpixbuf(960, 1720, 1920, 440).savev(f[:-3] + 'jpeg', 'jpeg', ['quality'], ['97'])
    if not f.endswith('0540.png'): os.remove(f)
PY2
  exit 0
fi
boot shell; shot desktop
windows; shot windows; menu quickSettings open; shot quick; menu quickSettings close; menu dateMenu open; shot calendar; menu dateMenu close
ev 'Main.overview.show()'; sleep 3; shot overview; ev 'Main.overview.hide()'; sleep 2
key 0xffe9 1; key 0xff09 1; key 0xff09 0; sleep 2; shot switcher; key 0xffe9 0; sleep 2
ev "$search._toggle_search_light()"; sleep 1.5; shot search-0
n=1; for text in c ca cal calc; do ev "Main.overview.searchEntry.clutter_text.set_text('$text')" >/dev/null; sleep 1.2; shot "search-$n"; n=$((n+1)); done
ev "$search.hide()"; sleep 1.5
ev 'imports.gi.St.Settings.get().slow_down_factor = 25'
ev "global.get_window_actors().map(a => a.meta_window).find(w => (w.get_wm_class() || '').toLowerCase().includes('nautilus')).minimize()"
for i in $(seq 100 160); do shot "lamp-$i" >/dev/null; done
ev 'imports.gi.St.Settings.get().slow_down_factor = 1'; sleep 2; closeall
for x in $(seq 540 12 1380); do point "$x" 1048; sleep 0.12; call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.ScreenshotArea 960 1720 1920 440 false "/out/dock-$(printf %04d "$x").png" >/dev/null; done
shot dockfull
kill "$shell"; exit 0
