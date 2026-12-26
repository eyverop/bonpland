#!/usr/bin/env bash
# bonpland: turns an Ubuntu GNOME desktop into the macOS Tahoe look, with one line.
# Everything lives in main() so that "curl | bash" never runs a half-downloaded script.

main() {
  set -Eeuo pipefail

  say()  { printf '\n\033[1;36m==>\033[0m \033[1m%s\033[0m\n' "$*"; }
  warn() { printf '\033[1;33m  ! %s\033[0m\n' "$*" >&2; }
  die()  { printf '\033[1;31m  x %s\033[0m\n' "$*" >&2; exit 1; }

  (( EUID != 0 )) || die "Run it as your normal user, without sudo. It asks for the password itself."
  command -v apt-get >/dev/null || die "This script is for Ubuntu."
  command -v gnome-shell >/dev/null || die "GNOME Shell is not installed. Kubuntu, Xubuntu and Ubuntu Server need: sudo apt install ubuntu-desktop"
  [[ -n ${DBUS_SESSION_BUS_ADDRESS:-} ]] || die "Open a terminal inside the desktop session and run it there."

  shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1)
  data=$HOME/.local/share
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT

  # Runs a noisy upstream script quietly. stdin is closed because it may be this very script;
  # The theme installer aborts on a terminal it cannot animate, and on Ubuntu 25.10 "logname" can give it no user.
  quiet() { TERM=xterm SUDO_USER=$(id -un) bash "$@" </dev/null >"$work/log" 2>&1 || { warn "${1##*/} failed (code $?):"; tail -30 "$work/log" >&2; return 1; }; }

  say "Installing packages (GNOME $shell)"
  sudo apt-get update -qq </dev/null
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl unzip sassc procps psmisc dconf-cli \
    libglib2.0-bin libglib2.0-dev-bin libxml2-utils gtk-update-icon-cache python3-gi \
    gnome-tweaks gnome-shell-extension-manager </dev/null >/dev/null

  backup=$data/bonpland/backup-$(date +%Y%m%d-%H%M%S)
  say "Saving your current settings in $backup"
  mkdir -p "$backup"
  dconf dump / > "$work/dconf.ini" # a failed dump must not leave an empty file, which would restore as "all defaults"
  mv "$work/dconf.ini" "$backup/"
  [[ ! -d $HOME/.config/gtk-4.0 ]] || cp -a "$HOME/.config/gtk-4.0" "$backup/"

  say "Installing the GNOME extensions"
  extensions=()
  add_extension user-theme@gnome-shell-extensions.gcampax.github.com
  add_extension blur-my-shell@aunetx
  add_extension search-light@icedman.github.com icedman/search-light
  add_extension dash2dock-lite@icedman.github.com icedman/dash2dock-lite
  add_extension CoverflowAltTab@palatis.blogspot.com
  add_extension compiz-alike-magic-lamp-effect@hermes83.github.com

  say "Building the MacTahoe theme (this is the slow part)"
  git clone -q --depth 1 https://github.com/vinceliuice/MacTahoe-gtk-theme.git "$work/theme"
  quiet "$work/theme/install.sh" -t all -b -l
  # Since 26.04 Ubuntu's own theme forces a black bar with !important, over any other theme.
  cat >> "$HOME/.themes/MacTahoe-Light-green/gnome-shell/gnome-shell.css" <<'CSS'
#panel, #panel:overview { background-color: transparent !important; }
CSS
  install_firefox_theme

  say "Installing icons, cursors, wallpaper and font"
  git clone -q --depth 1 https://github.com/vinceliuice/MacTahoe-icon-theme.git "$work/icons"
  mkdir -p "$data/icons" "$data/fonts" "$data/gnome-background-properties"
  quiet "$work/icons/install.sh"
  quiet "$work/theme/wallpaper/install-gnome-backgrounds.sh"
  curl -fsSL --retry 5 -o "$data/fonts/SF-Pro-Display-Regular.otf" \
    https://raw.githubusercontent.com/sahibjotsaggu/San-Francisco-Pro-Fonts/master/SF-Pro-Display-Regular.otf
  fc-cache -f "$data/fonts"

  say "Applying the settings"
  # What the video leaves untouched must be at its default too.
  for name in blur-my-shell dash2dock-lite search-light; do dconf reset -f "/org/gnome/shell/extensions/$name/"; done
  settings | dconf load /
  enable_extensions "${extensions[@]}"

  say "Done. Log out and back in to see it."
  echo "    Search: Ctrl+Super+Space. Your old settings: $backup"
}

supports() { # DIR: does the extension declare the running GNOME version?
  python3 -c 'import json,sys; sys.exit(sys.argv[2] not in json.load(open(sys.argv[1]))["shell-version"])' "$1/metadata.json" "$shell"
}

add_extension() { # UUID [GITHUB_REPO used when extensions.gnome.org has no build for this GNOME]
  local dir=$work/$1
  mkdir -p "$dir" "$data/gnome-shell/extensions"
  curl -fsSL --retry 5 -o "$dir.zip" "https://extensions.gnome.org/download-extension/$1.shell-extension.zip?shell_version=$shell"
  unzip -q "$dir.zip" -d "$dir"
  if ! supports "$dir" && [[ -n ${2:-} ]]; then
    rm -rf "$dir"; mkdir "$dir"
    curl -fsSL --retry 5 "https://codeload.github.com/$2/tar.gz/HEAD" | tar xz --strip-components=1 -C "$dir"
  fi
  supports "$dir" || { warn "$1 does not support GNOME $shell yet, skipped."; return 0; }
  glib-compile-schemas "$dir/schemas"
  rm -rf "$data/gnome-shell/extensions/$1"
  mv "$dir" "$data/gnome-shell/extensions/$1"
  extensions+=("$1")
}

firefox_profiles() {
  local dir
  for dir in "$HOME"/{snap/firefox/common/.mozilla/firefox,.var/app/org.mozilla.firefox/.mozilla/firefox,.mozilla/firefox,.config/mozilla/firefox}/*default*; do
    [[ ! -d $dir ]] || printf '%s\n' "$dir"
  done
}

install_firefox_theme() {
  local profile item saved skipped="Firefox theme skipped"
  command -v firefox >/dev/null || { warn "$skipped: Firefox is not installed."; return 0; }
  if pidof firefox firefox-bin >/dev/null; then
    printf '  Close Firefox and press Enter to theme it too... '
    { read -r </dev/tty; } 2>/dev/null || true
    ! pidof firefox firefox-bin >/dev/null || { warn "$skipped: it is open. Close it and run this again."; return 0; }
  fi
  # A Firefox that was never opened has no profile to theme yet.
  [[ -n $(firefox_profiles) ]] || timeout 20 firefox --headless </dev/null >/dev/null 2>&1 || true
  # The theme script deletes user.js and chrome/ from every profile.
  while read -r profile; do
    saved=$backup/firefox/${profile#"$HOME"/}
    mkdir -p "$saved"
    for item in user.js chrome; do
      [[ ! -e $profile/$item ]] || cp -a "$profile/$item" "$saved/" || {
        rm -rf "$backup/firefox" # restoring half a copy would delete what is missing from it
        warn "$skipped: could not back up $profile/$item."; return 0
      }
    done
  done < <(firefox_profiles)
  quiet "$work/theme/tweaks.sh" -f || warn "$skipped: its installer failed (see above)."
}

# Every value below was read from the video, frame by frame. One differs: the brightness of the panel is 0.6 there,
# but it had no effect with sigma 0. Newer versions of Blur my Shell do apply it and darken the bar.
settings() {
  cat <<INI
[org/gnome/desktop/background]
picture-uri='file://$data/backgrounds/MacTahoe/MacTahoe-day.jpeg'
picture-uri-dark='file://$data/backgrounds/MacTahoe/MacTahoe-night.jpeg'
picture-options='zoom'

[org/gnome/desktop/interface]
color-scheme='prefer-dark'
gtk-theme='MacTahoe-Dark-solid-pink'
icon-theme='MacTahoe-dark'
cursor-theme='MacTahoe'
font-name='SF Pro Display 11'

[org/gnome/shell/extensions/user-theme]
name='MacTahoe-Light-green'

# Recent versions only convert sigma and brightness into their new format when they start from version 3.
[org/gnome/shell/extensions/blur-my-shell]
settings-version=3

[org/gnome/shell/extensions/blur-my-shell/applications]
blur=true
customize=true
sigma=48
brightness=1.0
opacity=255
dynamic-opacity=true
blur-on-overview=false
enable-all=false

[org/gnome/shell/extensions/blur-my-shell/panel]
blur=true
customize=true
static-blur=false
sigma=0
brightness=1.0
override-background=false
unblur-in-overview=false

[org/gnome/shell/extensions/dash2dock-lite]
separator-thickness=1
edge-distance=0.66
dock-padding=1.0
border-radius=8.0
border-thickness=1
border-color=(1.0, 1.0, 1.0, 0.25)
customize-label=true
label-border-radius=6.0
label-border-thickness=1
apps-icon=false
trash-icon=true
downloads-icon=true
animation-magnify=0.2
animation-spread=0.23

[org/gnome/shell/extensions/search-light]
border-radius=7.0
border-color=(1.0, 1.0, 1.0, 0.45)
INI
}

enable_extensions() { # Adds to the user's own extensions, and pins the dock apps that exist here.
  /usr/bin/python3 - "$@" <<'PY' # not the one of a virtualenv or conda, which has no gi
import os, sys
from gi.repository import Gio

ours = sys.argv[1:]
ubuntu_dock = 'ubuntu-dock@ubuntu.com'
shell = Gio.Settings.new('org.gnome.shell')
enabled = [e for e in shell.get_strv('enabled-extensions') if e not in ours]
disabled = [e for e in shell.get_strv('disabled-extensions') if e not in ours]
if 'dash2dock-lite@icedman.github.com' in ours:
    enabled = [e for e in enabled if e != ubuntu_dock]
    disabled = [e for e in disabled if e != ubuntu_dock] + [ubuntu_dock]
shell.set_strv('enabled-extensions', enabled + ours)
shell.set_strv('disabled-extensions', disabled)
shell.set_boolean('disable-user-extensions', False)

dirs = [os.path.expanduser('~/.local/share')]
dirs += os.environ.get('XDG_DATA_DIRS', '/usr/local/share:/usr/share').split(':') + ['/var/lib/snapd/desktop']
dock = [  # left to right; the first one installed of each row
    ['org.gnome.Nautilus'],
    ['org.gnome.eog', 'org.gnome.Loupe'],
    ['org.gnome.Totem', 'org.gnome.Showtime'],
    ['org.gnome.Calendar'],
    ['firefox_firefox', 'firefox', 'org.mozilla.firefox'],
    ['org.gnome.Shotwell', 'shotwell'],
    ['org.gnome.Terminal', 'org.gnome.Ptyxis'],
    ['org.gnome.SystemMonitor', 'gnome-system-monitor', 'net.nokyan.Resources'],
]
exists = lambda app: any(os.path.exists(f'{d}/applications/{app}.desktop') for d in dirs)
pinned = [next(filter(exists, row), None) for row in dock]
shell.set_strv('favorite-apps', [f'{app}.desktop' for app in pinned if app])
Gio.Settings.sync()
PY
}

main "$@"
