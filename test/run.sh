#!/usr/bin/env bash
# Runs as root in a clean ubuntu:XX.XX container. "setup" adds a desktop and a user; then, with systemd running,
# it installs as that user, boots a real GNOME Shell and checks it.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
here=$(cd "$(dirname "$0")" && pwd)
export BONPLAND_SOURCE=$here/..
export BONPLAND_SKIP_CHROME=1 # This fixture supplies its own Chrome launcher. The ISO test installs the browser.

if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo ca-certificates curl dconf-cli systemd-sysv libpam-systemd dbus-user-session gnome-shell \
    gnome-shell-extension-ubuntu-dock gsettings-desktop-schemas libgl1-mesa-dri libegl1 xwayland yaru-theme-gnome-shell librsvg2-common fontconfig nautilus xdg-user-dirs ubuntu-settings python3-gi gir1.2-gtk-4.0 gnome-control-center >/dev/null
  curl -fsSL https://packages.mozilla.org/apt/repo-signing-key.gpg -o /etc/apt/keyrings/mozilla.asc
  echo "deb [signed-by=/etc/apt/keyrings/mozilla.asc] https://packages.mozilla.org/apt mozilla main" > /etc/apt/sources.list.d/mozilla.list
  printf 'Package: firefox*\nPin: origin packages.mozilla.org\nPin-Priority: 1000\n' > /etc/apt/preferences.d/mozilla
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends firefox eog totem gnome-calendar shotwell gnome-terminal gnome-system-monitor gdm3 ubuntu-session flatpak >/dev/null
  systemctl mask gdm gdm3 # there is no screen to start it on. Without the sessions of ubuntu-session, GDM 42 sometimes aborts: "no session desktop files installed"
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester
  exit
fi

if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester
  bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER PART="${PART:-}" XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$here/run.sh"
fi

fail() { echo "FAIL: $*" >&2; exit 1; }
# The user's own things must survive.
gsettings set org.gnome.shell enabled-extensions "['mine@example.com']"
mine=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/ # their own shortcut, on keys that we want too
gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "['$mine']"
for pair in "name mine" "command mine" "binding <Shift><Super>9"; do gsettings set "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$mine" "${pair%% *}" "${pair#* }"; done
xdg-user-dirs-update # as the first login does
# Someone who already used Blur my Shell must get the values too.
dconf write /org/gnome/shell/extensions/blur-my-shell/settings-version 15
tiling=$(gsettings get org.gnome.mutter edge-tiling)$(gsettings get org.gnome.desktop.wm.keybindings maximize)
mkdir -p ~/.mozilla/firefox/abc.default/chrome; echo 'user_pref("mine", 1);' > ~/.mozilla/firefox/abc.default/user.js

# Launchers of browsers: from their packages, and one that the user already changed.
mkdir -p ~/.local/share/applications; echo mine > ~/.local/share/applications/chromium.desktop
launcher() { printf '%s\n' '[Desktop Entry]' Type=Application "Name=$1" "${@:2}" | sudo tee "/usr/share/applications/$1.desktop" >/dev/null; }
launcher google-chrome 'Exec=/usr/bin/google-chrome-stable %U' '[Desktop Action new-private-window]' 'Exec=/usr/bin/google-chrome-stable --incognito'
launcher com.brave.Browser 'Exec=/usr/bin/flatpak run --command=brave com.brave.Browser --enable-features=Mine @@u %U @@'
launcher chromium 'Exec=/usr/bin/chromium %U'
launcher vivaldi 'Exec=/usr/bin/vivaldi --enable-features=MiddleClickAutoscroll %U'
# Text opens in the editor of the system, and Markdown in one that the user chose.
launcher org.gnome.TextEditor 'Exec=/usr/bin/true %U' 'MimeType=text/plain;'
launcher mine-markdown 'Exec=/usr/bin/true %U' 'MimeType=text/markdown;'
sudo update-desktop-database -q /usr/share/applications 2>/dev/null || true
gio mime text/plain org.gnome.TextEditor.desktop >/dev/null; gio mime text/markdown mine-markdown.desktop >/dev/null
opens() { LC_ALL=C gio mime "$1" | sed -n '1s/.*: //p'; }

dock=~/.local/share/gnome-shell/extensions/dash-to-dock@micxgx.gmail.com # what matters here is its style file
mkdir -p "$dock"; echo mine > "$dock/stylesheet.css"
login=/usr/share/gnome-shell/theme/Yaru/gnome-shell-theme.gresource
cp "$login" /tmp/login.gresource
flatpak remote-add --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak override --user --env=MINE=1

# It restarts at the end only on a terminal, when nothing failed and nobody presses Ctrl+C.
restarts() { # FAILED INTERRUPT: runs that part of the script on a terminal, with a computer that only says so
  sed '$d' "$here/../install.sh" > /tmp/parts.sh
  cat > /tmp/restarts.sh <<SH
source /tmp/parts.sh
warn() { echo "\$*"; }
sleep() { [[ -z "$2" ]] || kill -INT \$\$; }
systemctl() { echo "RESTARTED \$*"; }
failed=$1
restart_computer
SH
  script -qec 'bash /tmp/restarts.sh' /dev/null </dev/null
}
[[ $(restarts '' '') == *"RESTARTED reboot"* ]] || fail "it does not restart: $(restarts '' '')"
[[ $(restarts 1 '') != *RESTARTED* ]] || fail "it restarts after a failure"
[[ $(BONPLAND_NO_RESTART=1 restarts '' '') != *RESTARTED* ]] || fail "it restarts in the middle of debian-gnome.py"
[[ $(restarts '' 1) == *"Not restarting"* && $(restarts '' 1) != *RESTARTED* ]] || fail "Ctrl+C does not stop the restart"

SECONDS=0; cat "$here/../install.sh" | bash; echo "installed in ${SECONDS}s"
# The parts of the desktop, each on a desktop of its own at the same time. Without PART, all of them one after another.
bad=0
part() { local name; for name in "$@"; do SECONDS=0; bash "$here/$name.sh" || bad=1; echo "$name took ${SECONDS}s"; done; }
case ${PART:-} in
  snip) part snip; exit "$bad" ;;
  tools) part templates keys windows widgets control; exit "$bad" ;;
  '' | core) ;;
  *) part "$PART"; exit "$bad" ;; # one of them, such as windows
esac

[[ $(opens text/plain) == top.eyver.bonpland.Notes.desktop ]] || fail "text opens in $(opens text/plain)"
[[ $(opens text/markdown) == mine-markdown.desktop ]] || fail "the application that the user chose for Markdown is now $(opens text/markdown)"
command -v vlc >/dev/null || fail "VLC is not installed"
for variant in Light Dark-solid Dark-solid-alt-pink Light-alt-green-nord Dark-solid-pink-nord; do
  [[ -e ~/.themes/MacTahoe-$variant/gtk-3.0/gtk.css ]] || fail "variant $variant missing: $(ls ~/.themes)"
done
[[ -e $dock/stylesheet.css.bak && ! -e $dock/stylesheet.css ]] || fail "Dash to Dock keeps its style"
mv "$dock" ~/dock # not a real extension: out of the way of the shell
flatpak info --user org.gtk.Gtk3theme.MacTahoe-Dark-solid >/dev/null || fail "Flatpak theme missing"
[[ $(flatpak override --user --show) == *xdg-config/gtk-4.0* ]] || fail "Flatpak cannot read the GTK 4 theme"
grep -q '^Icon=bonpland-settings-sound$' ~/.local/share/applications/gnome-sound-panel.desktop || fail "Settings keeps its plain icons"
[[ -s ~/.local/share/icons/hicolor/128x128/apps/bonpland-settings-sound-symbolic.png ]] || fail "the icon of Sound was not drawn"
grep -q '^/\* bonpland golden \*/$' ~/.config/gtk-4.0/gtk.css || fail "the GTK 4 windows do not have our style"
# The login screen reads the same names as before, now with the new style.
[[ $(readlink -f /usr/share/gnome-shell/gdm-theme.gresource) == "$login" ]] || fail "GDM reads $(readlink -f /usr/share/gnome-shell/gdm-theme.gresource)"
echo "login theme, files that are gone:"; comm -23 <(gresource list /tmp/login.gresource | sort) <(gresource list "$login" | sort)
gresource extract "$login" /org/gnome/shell/theme/gdm.css | grep background.png >/dev/null || fail "login screen without the theme"
[[ ! -e $login.bak ]] || fail "old login theme left behind"
# Options after the install line reach the theme, and a wrong one stops there.
if refused=$(bash "$here/../install.sh" --nope 2>&1); then fail "a wrong option was accepted"; fi
[[ $refused == *"Unrecognized installation option"* ]] || fail "options do not reach the theme: $refused"

grep -q mine ~/.local/share/bonpland/backup-*/firefox/.mozilla/firefox/abc.default/user.js || fail "user.js was not backed up"
grep -q legacyUserProfileCustomizations ~/.mozilla/firefox/abc.default/user.js || fail "Firefox theme missing"
grep -q '^user_pref("general.autoScroll", true);' ~/.mozilla/firefox/abc.default/user.js || fail "Firefox does not scroll with the wheel button"
launchers=~/.local/share/applications flag=--enable-features=MiddleClickAutoscroll
[[ $(grep -h ^Exec "$launchers/google-chrome.desktop") == "Exec=/usr/bin/google-chrome-stable $flag %U"$'\n'"Exec=/usr/bin/google-chrome-stable --incognito $flag" ]] || fail "Chrome: $(<"$launchers/google-chrome.desktop")"
[[ $(grep -h ^Exec "$launchers/com.brave.Browser.desktop") == "Exec=/usr/bin/flatpak run --command=brave com.brave.Browser --enable-features=Mine,MiddleClickAutoscroll @@u %U @@" ]] || fail "Brave: $(<"$launchers/com.brave.Browser.desktop")"
[[ $(grep -h ^Exec "$launchers/vivaldi.desktop") == "Exec=/usr/bin/vivaldi $flag %U" ]] || fail "Vivaldi: $(<"$launchers/vivaldi.desktop")"
[[ $(<"$launchers/chromium.desktop") == mine && ! -e $launchers/firefox.desktop ]] || fail "launchers of the user changed"
[[ $(gsettings get org.gnome.shell enabled-extensions) == *mine@example.com* ]] || fail "user extensions lost"
for f in ~/.themes/MacTahoe-{Light/gnome-shell,Dark-solid/gtk-3.0,Light-solid/gtk-3.0} ~/.config/gtk-4.0/gtk.css \
  ~/.local/share/icons/MacTahoe{-dark/index.theme,-light/index.theme,/cursors} ~/.local/share/backgrounds/{MacTahoe/MacTahoe-{day,night}.jpeg,bonpland/bonpland-{light,dark}.jpg} ~/.local/share/gnome-background-properties/bonpland.xml; do
  [[ -e $f ]] || fail "$f missing"
done
cmp ~/.config/gtk-4.0/windows-assets/titlebutton-close.png ~/.themes/MacTahoe-Dark/gtk-4.0/windows-assets/titlebutton-close.png || fail "GTK 4 has the window buttons of another variant"
[[ $(gsettings get org.gnome.desktop.background picture-uri-dark) == *bonpland-dark.jpg* ]] || fail "wallpaper: $(gsettings get org.gnome.desktop.background picture-uri-dark)"
[[ $(gsettings get org.gnome.shell favorite-apps | tr ',' '\n' | wc -l) == 9 ]] || fail "dock: $(gsettings get org.gnome.shell favorite-apps)"
[[ $(fc-list : family style | grep -cE '^SF (Pro Display|Mono)') == 6 ]] || fail "fonts: $(fc-list : family style | grep '^SF')"
# Every key we write must exist in the installed extension with a value it accepts.
for name in dash2dock-lite@icedman.github.com:dash2dock-lite search-light@icedman.github.com:search-light CoverflowAltTab@palatis.blogspot.com:coverflowalttab kiwi@kemma:kiwi kiwimenu@kemma:kiwimenu global-menu@unmade.space:global-menu clipboard-indicator@tudmotu.com:clipboard-indicator tilingshell@ferrarodomenico.com:tilingshell rounded-window-corners@fxgn:rounded-window-corners-reborn; do
  dir=~/.local/share/gnome-shell/extensions/${name%:*}/schemas id=org.gnome.shell.extensions.${name#*:}
  [[ -d $dir ]] || continue
  while IFS='=' read -r key value; do
    got=$(gsettings --schemadir "$dir" get "$id" "$key") || fail "$id has no $key"
    python3 -c 'import sys; a,b=map(lambda s: eval(s.replace("true","True").replace("false","False").replace("@as ","").replace("uint32 ","").replace("<","").replace(">","")),sys.argv[1:]); sys.exit(a!=b)' "$value" "$got" || fail "$id $key: $value became $got"
  done < <(dconf dump "/org/gnome/shell/extensions/${name#*:}/" | grep '=')
done

# The light and dark styles: GTK 3, icons and GTK 4 follow the switch.
interface() { gsettings "$1" org.gnome.desktop.interface "${@:2}"; }
follows() {
  local style css=~/.config/gtk-4.0
  for style in Light:default Dark:prefer-dark; do
    interface set color-scheme "${style#*:}"; style=${style%:*}
    for _ in $(seq 20); do [[ $(interface get gtk-theme) != "'MacTahoe-$style-solid'" ]] || break; sleep 0.5; done; sleep 1
    [[ $(interface get gtk-theme)$(interface get icon-theme) == "'MacTahoe-$style-solid''MacTahoe-${style,,}'" ]] || fail "style $style: $(interface get gtk-theme) $(interface get icon-theme) $(systemctl --user status bonpland-style 2>&1)"
    grep -q prefers-color-scheme $css/gtk.css || cmp $css/gtk.css "$css/gtk-$style.css" || fail "GTK 4 is not $style"
  done
}
follows
python3 - <<'PY' || fail "GTK 4 does not choose between light and dark"
import os, gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk
def load(name, scheme=None):
    errors, css = [], Gtk.CssProvider()
    css.connect('parsing-error', lambda _, section, error: errors.append(f'{section.to_string()}: {error.message}'))
    if scheme is not None: css.props.prefers_color_scheme = scheme
    css.load_from_path(os.path.expanduser(f'~/.config/gtk-4.0/{name}.css'))
    return css.to_string(), errors
if hasattr(Gtk, 'InterfaceColorScheme'):
    for name in 'Light', 'Dark':
        (alone, before), (both, after) = load(f'gtk-{name}'), load('gtk', getattr(Gtk.InterfaceColorScheme, name.upper()))
        print(name, len(both), 'errors', len(before), len(after), after[:3])
        assert len(both) > 1000 and both == alone
else:
    assert os.path.islink(os.path.expanduser('~/.config/gtk-4.0/gtk.css'))
PY

[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
call() { gdbus call --session --timeout 20 -d org.gnome.Shell -o "$1" -m "$2" "${@:3}"; }
boot() { # NAME [VARIABLE=VALUE...]
  env "${@:2}" gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >"/out/$1.log" 2>&1 & shell=$!
  for _ in $(seq 40); do [[ $(call /org/gnome/Shell org.gnome.Shell.Eval 'Main.layoutManager._startingUp' 2>/dev/null) != *false* ]] || break; sleep 1; done
}
stop() { kill "$shell"; wait "$shell" || true; }
scroll=/etc/systemd/system/bonpland-scroll.service
if grep -qx 'VERSION_ID="26.04"' /etc/os-release; then
  program=/usr/local/libexec/bonpland-scroll
  cmp "$program" "$here/../dist/bonpland-scroll-x86_64"
  sudo systemctl stop bonpland-scroll
  sudo install -m 755 "$here/reference/bonpland-scroll" "$program"
  python3 "$here/bench.py" wheel python
  sudo systemctl stop bonpland-scroll
  sudo install -m 755 "$here/../dist/bonpland-scroll-x86_64" "$program"
  python3 "$here/bench.py" wheel rust
fi
if [[ $(gnome-shell --version) == *' 42.'* ]]; then [[ ! -e $scroll ]] || fail "a scrolling service without its extension"
else python3 "$here/wheel.py" service || fail "the scrolling service"; fi # before the desktop, whose extension would take the place of the test
boot shell
call /org/gnome/Shell org.gnome.Shell.Eval 'Main.overview.hide()' || { grep -m4 -A14 -E 'JS ERROR|-ERROR' /out/shell.log; tail -5 /out/shell.log; fail "GNOME Shell did not start"; }
sleep 6
call /org/gnome/Shell org.gnome.Shell.Eval 'Main.messageTray.getSources().forEach(s => s.destroy())' || true
sleep 1
call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.Screenshot false false /out/desktop.png || true

bad=0 gnome=$(gnome-shell --version | grep -oE '[0-9]+' | head -1)
case $(gnome-shell --version) in
  *' 42.'*) want=8 ;; # no clock on the right, menus or own extension
  *' 46.'*) want=13 ;; # no application menu
  *' 51.'*) want=12 ;; # no Search Light or Dash2Dock yet
  *) want=14 ;;
esac
(( $(ls ~/.local/share/gnome-shell/extensions | wc -l) == want )) || fail "expected $want extensions: $(ls ~/.local/share/gnome-shell/extensions)"
for dir in ~/.local/share/gnome-shell/extensions/*/; do
  uuid=$(basename "$dir"); state=$(call /org/gnome/Shell org.gnome.Shell.Eval "Main.extensionManager.lookup('$uuid')?.state")
  if [[ $uuid == bonpland-lock@eyverop ]]; then
    # Enabled in the settings but inactive until GNOME enters unlock-dialog.
    [[ $state != "(true, '1')" && $(gsettings get org.gnome.shell enabled-extensions) == *"$uuid"* ]] || fail "$uuid: $state"
    continue
  fi
  echo "$uuid: $state"; [[ $state == "(true, '1')" ]] || bad=1 # 1 is active
done
bar=$(call /org/gnome/Shell org.gnome.Shell.Eval 'Main.panel.get_theme_node().get_background_color().alpha')
[[ $bar == "(true, '0')" ]] || fail "the top bar is not transparent: $bar"
where() { call /org/gnome/Shell org.gnome.Shell.Eval "['left','center','right'].find(b => Main.panel['_'+b+'Box'].get_children().some(c => c.visible && $1))"; }
if (( gnome >= 45 )); then
  [[ $(where 'c === Main.panel.statusArea.dateMenu.container') == *right* ]] || fail "the clock is not on the right"
  [[ $(where 'c === Main.panel.statusArea.activities?.container') != *left* ]] || fail "Activities is still in the bar"
fi
if (( gnome >= 45 )); then # the volume in the top right corner, the overview without a smaller copy of the wallpaper
  call /org/gnome/Shell org.gnome.Shell.Eval "const i = new imports.gi.Gio.ThemedIcon({name: 'audio-volume-high-symbolic'}); Main.osdWindowManager.showAll ? Main.osdWindowManager.showAll(i, null, 0.6, 1) : Main.osdWindowManager.show(-1, i, null, 0.6, 1)" >/dev/null; sleep 1
  osd=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => { const b = Main.osdWindowManager._osdWindows[0]._hbox, [x, y] = b.get_transformed_position(); return [x + b.width > 1800 && y > 20 && y < 150, x, y, b.width].join(' '); })()")
  echo "volume in the corner: $osd"; [[ $osd == *'"true '* ]] || fail "the volume is not in the top right corner"
  call /org/gnome/Shell org.gnome.Shell.Eval 'Main.overview.show()' >/dev/null; sleep 2
  frames=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => { const all = [], walk = a => { if (a._bgManager && a._bin) all.push(a._bin.opacity); a.get_children().forEach(walk); }; walk(Main.layoutManager.overviewGroup); return [all.length > 0 && all.every(o => o === 0), ...all].join(' '); })()")
  echo "overview over the whole wallpaper: $frames"; [[ $frames == *'"true '* ]] || fail "the overview shrinks the wallpaper"
  call /org/gnome/Shell org.gnome.Shell.Eval 'Main.overview.hide()' >/dev/null; sleep 2
fi
if [[ -d ~/.local/share/gnome-shell/extensions/dash2dock-lite@icedman.github.com ]]; then
  apps=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => { const all = [], walk = a => { if (a.mapped && /^view-app-grid/.test(a.icon_name ?? '') && a.get_paint_opacity() > 0) all.push(a.icon_name); a.get_children().forEach(walk); }; walk(Main.uiGroup); return [all.includes('view-app-grid'), ...all].join(' '); })()")
  echo "Apps in the dock, in colour: $apps"; [[ $apps == *'"true '* ]] || fail "the dock has no Apps icon in colour"
fi
# Minimizing Files must end in the icon of Files, and the menu of the application must look like one of macOS.
WAYLAND_DISPLAY=wayland-0 nautilus --new-window "$HOME" >/dev/null 2>&1 &
win="global.get_window_actors().find(a => /nautilus/i.test(a.meta_window.get_wm_class() ?? ''))"
for _ in $(seq 30); do [[ $(call /org/gnome/Shell org.gnome.Shell.Eval "String(!!$win)") != *true* ]] || break; sleep 1; done; sleep 4
lamp=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => {
  const icons = [], walk = a => { if (a.mapped && /nautilus/i.test(a._delegate?.app?.get_id() ?? '') && a.get_transformed_size()[0] > 8) icons.push(a); a.get_children().forEach(walk); };
  walk(Main.uiGroup);
  const to = Main.extensionManager.lookup('compiz-alike-magic-lamp-effect@hermes83.github.com').stateObj.getIcon($win), x = to.x + to.width / 2, bottom = Main.layoutManager.primaryMonitor.height, y = to.y + to.height < bottom - 1 ? to.y + to.height / 2 : bottom - to.height;
  return [icons.some(a => { const [left, top] = a.get_transformed_position(), [width, height] = a.get_transformed_size(); return Math.abs(left + width / 2 - x) < width / 3 && Math.abs(top + height / 2 - y) < height / 3; }), x, y, ...icons.map(a => [...a.get_transformed_position(), ...a.get_transformed_size()].join('+'))].join(' ');
})()")
echo "lamp ends in the icon: $lamp"
[[ $lamp == *'"true '* ]] || fail "windows do not minimize into their icon"
grep -q 'this.icon.height / 2;' ~/.local/share/gnome-shell/extensions/compiz-alike-magic-lamp-effect@hermes83.github.com/extension.js || fail "windows slide past their icon"
if [[ -d ~/.local/share/gnome-shell/extensions/global-menu@unmade.space ]]; then
  call /org/gnome/Shell org.gnome.Shell.Eval "$win.meta_window.activate(global.get_current_time())" >/dev/null; sleep 2
  menu=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => {
    global.B = Object.values(Main.panel.statusArea).find(b => b._globalMenuButton && !b._globalMenuAppName && b.mapped); global.B.menu.open(false); return global.B._titleLabel.text;
  })()"); sleep 2
  menu+=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => {
    const keys = [], walk = a => { if (a.has_style_class_name?.('global-menu-accel')) keys.push(a.text); a.get_children().forEach(walk); }; walk(global.B.menu.box);
    return [Math.abs(global.B.menu.box.get_transformed_position()[0] - global.B.get_transformed_position()[0]) < 2, keys.some(k => /[⌃⌥⇧⌘]/.test(k)), !keys.some(k => /Ctrl|Shift|Alt/.test(k)), global.B.menu.isOpen, global.B.get_transformed_position()[0], global.B.menu.box.get_transformed_position()[0], ...keys].join(' ');
  })()")
  echo "menu under its title, with symbols: $menu"
  [[ $menu == *'"true true true true '* ]] || fail "the menu of the application does not look like macOS"
  call /org/gnome/Shell org.gnome.Shell.Eval 'global.B.menu.close(false)' >/dev/null
fi
if (( gnome == 51 )); then # Ubuntu Dock stays: as wide as its icons, at the bottom
  dock_box=$(call /org/gnome/Shell org.gnome.Shell.Eval "(() => { const find = a => a.name === 'dashtodockContainer' ? a : a.get_children().map(find).find(Boolean); const d = find(Main.uiGroup), b = d.get_children()[0]; return [d._position ?? d.position, Math.round(b.width), Math.round(b.height)].join(' '); })()")
  echo "Ubuntu Dock: $dock_box"
  read -r _ _ width height <<<"$(tr -d "',\")" <<<"$dock_box")"
  (( width > height && width < 1900 )) || fail "Ubuntu Dock is not a dock at the bottom: $dock_box"
fi
if (( gnome >= 45 )); then
  python3 "$here/wheel.py" shell || fail "scrolling with the wheel button"
fi
follows # again, now that Kiwi has rewritten gtk.css
[[ $(grep -c Kiwi ~/.config/gtk-4.0/gtk.css) == 0 && ! -e ~/.config/gtk-3.0/gtk.css ]] || fail "Kiwi changed the GTK theme"
python3 - <<'PY' || fail "Blur my Shell ignores the values of the video"
import os
from gi.repository import Gio
base = 'org.gnome.shell.extensions.blur-my-shell'
source = Gio.SettingsSchemaSource.new_from_directory(
    os.path.expanduser('~/.local/share/gnome-shell/extensions/blur-my-shell@aunetx/schemas'), None, False)
get = lambda name: Gio.Settings.new_full(source.lookup(name, False), None, None)
for part, sigma, brightness in ('applications', 48, 1.0), ('panel', 0, 1.0), ('appfolder', 30, 1.0):
    s = get(f'{base}.{part}')
    if part == 'applications' and s.props.settings_schema.has_key('static-blur'):
        print(part, s.get_string('pipeline'), s.get_strv('whitelist'))
        assert s.get_boolean('static-blur') and not s.get_boolean('dynamic-opacity') and s.get_string('pipeline') == 'bonpland_window' and 'org.gnome.Nautilus' in s.get_strv('whitelist')
        continue
    if 'pipeline' in s.props.settings_schema.list_keys() and 'pipelines' in get(base).props.settings_schema.list_keys():
        effect = get(base).get_value('pipelines').unpack()[s.get_string('pipeline')]['effects'][0]
        effect = effect.get('params', effect)
        print(part, effect)
        assert (effect['unscaled_radius'], effect['brightness']) == (sigma * 2, brightness)
        assert not s.get_boolean('pipeline-auto-mode')
    else:
        print(part, s.get_int('sigma'), s.get_double('brightness'))
        assert (s.get_boolean('customize'), s.get_int('sigma'), s.get_double('brightness')) == (True, sigma, brightness)
PY
grep -iE 'JS ERROR|error in extension' /out/shell.log | sort | uniq -c | head -20 || true
(( bad == 0 )) || fail "some extension did not load"
if [[ -d ~/.local/share/gnome-shell/extensions/search-light@icedman.github.com ]]; then # opening and closing the search used to crash GNOME Shell
  search="Main.extensionManager.lookup('search-light@icedman.github.com').stateObj"
  for close in _toggle_search_light _onFullScreen hide; do
    call /org/gnome/Shell org.gnome.Shell.Eval "$search._toggle_search_light()" >/dev/null; sleep 1
    [[ $(call /org/gnome/Shell org.gnome.Shell.Eval "$search._visible") == *true* ]] || fail "the search does not open"
    call /org/gnome/Shell org.gnome.Shell.Eval "$search.$close()" >/dev/null || fail "GNOME Shell crashed closing the search with $close"; sleep 1
    [[ $(call /org/gnome/Shell org.gnome.Shell.Eval "$search._visible") == *false* ]] || fail "the search does not close with $close"
  done
fi
bash "$here/gtk.sh" || bad=1
notes_dir=/usr/local/share/bonpland-notes
cmp "$notes_dir/index.html" "$here/../notes/index.html"
cmp "$notes_dir/bonpland-notes" "$here/../dist/bonpland-notes-x86_64"
if grep -qx 'VERSION_ID="26.04"' /etc/os-release; then
  # Use the original Python host, page and interpreter cache on this same desktop.
  sudo apt-get install -y -qq gir1.2-webkit-6.0 >/dev/null
  ref=/usr/local/share/notes-reference
  sudo install -D -m 644 -t "$ref" "$here"/../notes/{store.py,search.py,index.html}
  sudo install -m 755 "$here/../notes/app.py" "$ref/"
  sudo /usr/bin/python3 -m compileall -q "$ref"
  NOTES_BENCH_APP="$ref/app.py" timeout 120 python3 "$here/notes.py" benchmark
  timeout 120 python3 "$here/notes.py" benchmark
fi
sudo install -m 755 "$here/../dist/bonpland-notes-test" "$notes_dir/bonpland-notes-test"
timeout 300 python3 "$here/notes.py" outside || bad=1
timeout 300 python3 "$here/notes.py" inside en_US.UTF-8 default || bad=1
timeout 300 python3 "$here/notes.py" inside es_ES.UTF-8 prefer-dark || bad=1
interface set color-scheme default
stop
[[ -n ${PART:-} ]] || part snip templates keys windows widgets control glass photos
part phone # here, because --restore must leave nothing of it
[[ -e "$(xdg-user-dir TEMPLATES)/Word Document.docx" ]] || fail "no templates"

# Another user of the computer, with Ubuntu's own dark style and accent, must not be left without a style.
boot other GSETTINGS_BACKEND=memory
call /org/gnome/Shell org.gnome.Shell.Eval "const s = new imports.gi.Gio.Settings({schema_id: 'org.gnome.desktop.interface'}); s.set_string('gtk-theme', 'Yaru-blue-dark'); s.set_string('color-scheme', 'prefer-dark'); Main.overview.hide()"
sleep 3
style=$(call /org/gnome/Shell org.gnome.Shell.Eval 'imports.gi.St.ThemeContext.get_for_stage(global.stage).get_theme().default_stylesheet?.get_uri()')
echo "style of another user: $style"
[[ $style == *.css* ]] || { echo "FAIL: another user has no style"; bad=1; }
call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.Screenshot false false /out/other.png || true
stop

# The login screen: GNOME Shell in the mode that GDM uses. It only draws it if GDM itself answers.
session=()
[[ $(gnome-shell --version) != *' 42.'* ]] || session=(XDG_SESSION_ID=none) # without one, GNOME 42 breaks outside a real session
for try in 1 2 3; do # without a screen, GDM sometimes goes away before GNOME Shell asks for it
  sudo /usr/sbin/gdm3 >/dev/null 2>&1 &
  for _ in $(seq 40); do ! busctl --system status org.gnome.DisplayManager >/dev/null 2>&1 || break; sleep 0.5; done
  boot login GNOME_SHELL_SESSION_MODE=gdm "${session[@]}"
  sleep 4
  background=$(call /org/gnome/Shell org.gnome.Shell.Eval '[Main.screenShield._dialog?.constructor.name, Main.screenShield._lockDialogGroup.get_theme_node().get_background_image()?.get_uri()].join(" ")')
  [[ $background == *'screenShield is null'* ]] && (( try < 3 )) || break
  echo "GDM did not answer, again"; stop; sudo pkill -x gdm3 || true; sleep 2
done
echo "login screen: $background"
[[ $background == *background.png* ]] || { echo "FAIL: the login screen does not show the theme"; bad=1; }
call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.Screenshot false false /out/login.png || true
grep -h 'JS ERROR' /out/other.log /out/login.log | sort | uniq -c || true
stop; sudo pkill -x gdm3 || true

systemctl --user stop bonpland-style 2>/dev/null || true # it would answer the changes of the test
python3 "$here/setup.py" || fail "bonpland-setup does not do what the Python did"
systemctl --user start bonpland-style 2>/dev/null || true

mv ~/dock "$dock"
gio mime text/plain top.eyver.bonpland.Notes.desktop >/dev/null # the test of the wheel changed it
echo 'user_pref("general.autoScroll", false);' | tee -a ~/.mozilla/firefox/abc.default/user.js > ~/.mozilla/firefox/abc.default/prefs.js # what the user wrote after installing
bash "$here/../install.sh" --restore
cmp /tmp/login.gresource "$login" || fail "login screen not restored"
[[ $(<"$dock/stylesheet.css") == mine ]] || fail "Dash to Dock not restored"
[[ $(flatpak override --user --show) == *MINE=1* && $(flatpak override --user --show) != *gtk-4.0* ]] || fail "Flatpak not restored: $(flatpak override --user --show)"
[[ $(flatpak list --user) != *MacTahoe* ]] || fail "Flatpak theme left behind"
[[ $(gsettings get org.gnome.shell enabled-extensions) == "['mine@example.com']" ]] || fail "extensions not restored"
[[ $(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings) == "['$mine']" && -z $(ls "$(xdg-user-dir TEMPLATES)") ]] || fail "shortcuts or templates not restored"
[[ $(gsettings get org.gnome.desktop.interface gtk-theme) != *MacTahoe* ]] || fail "theme not restored"
own='user_pref("general.autoScroll", false);'
[[ $(<~/.mozilla/firefox/abc.default/prefs.js) == "$own" && $(<~/.mozilla/firefox/abc.default/user.js) == 'user_pref("mine", 1);' && -d ~/.mozilla/firefox/abc.default/chrome && -z $(ls -A ~/.mozilla/firefox/abc.default/chrome) ]] || fail "Firefox not restored"
[[ ! -e ~/.config/gtk-4.0/gtk.css ]] || fail "GTK 4 not restored"
[[ ! -e ~/.local/share/applications/gnome-sound-panel.desktop && -z $(ls ~/.local/share/icons/hicolor/128x128/apps/bonpland-settings-* 2>/dev/null) ]] || fail "the icons of Settings are still there"
[[ ! -e ~/.local/share/backgrounds/bonpland && ! -e ~/.local/share/gnome-background-properties/bonpland.xml ]] || fail "our wallpaper is still there"
[[ -e $launchers/chromium.desktop && ! -e $launchers/google-chrome.desktop && ! -e $launchers/com.brave.Browser.desktop ]] || fail "launchers left behind: $(ls "$launchers")"
[[ ! -e /etc/systemd/system/bonpland-scroll.service && ! -e /usr/local/libexec/bonpland-scroll && ! -e /run/bonpland-scroll && -z $(ls /usr/lib/*/nautilus/extensions-4/libbonpland-files.so ~/.local/share/bonpland/{files-enabled,bonpland-setup} 2>/dev/null; ls ~/.local/share/nautilus-python/extensions 2>/dev/null) ]] || fail "the scrolling service is still there"
[[ $(systemctl --user is-active bonpland-style) != active && ! -e ~/.config/systemd/user/bonpland-style.service ]] || fail "the style service is still there"
[[ $(gsettings get org.gnome.desktop.wm.preferences button-layout) != *close,* ]] || fail "window buttons not restored"
[[ $(gsettings get org.gnome.mutter edge-tiling)$(gsettings get org.gnome.desktop.wm.keybindings maximize) == "$tiling" && -z $(dconf read /org/gnome/shell/disabled-extensions) ]] || fail "the tiling of Ubuntu is not restored"
! pgrep -u "$EUID" -f gsconnect@andyholmes.github.io || fail "GSConnect is still running"
left=$(find ~/.local/share/{dbus-1,applications,nautilus-python} -iname "*gsconnect*" 2>/dev/null) || true
[[ -z $left ]] || fail "GSConnect left $left"
[[ ! -e /usr/local/share/bonpland-notes && ! -e /usr/local/share/applications/top.eyver.bonpland.Notes.desktop && ! -e /etc/apparmor.d/bonpland-notes ]] || fail "Notes is still there"
[[ -s ~/.local/share/bonpland-notes/notes.db ]] || fail "the notes of the user are gone"
[[ $(opens text/plain) == org.gnome.TextEditor.desktop && $(opens text/markdown) == mine-markdown.desktop ]] || fail "after restoring, text opens in $(opens text/plain)"
(( bad == 0 )) || fail "see above"
echo "OK $(gnome-shell --version)"
