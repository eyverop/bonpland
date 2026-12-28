#!/usr/bin/env bash
# bonpland: turns an Ubuntu GNOME desktop into the macOS Tahoe look, with one line.
# Everything lives in main() so that "curl | bash" never runs a half-downloaded script.

main() {
  set -Eeuo pipefail

  say()  { printf '\n\033[1;36m==>\033[0m \033[1m%s\033[0m\n' "$*"; }
  warn() { printf '\033[1;33m  ! %s\033[0m\n' "$*" >&2; }
  failed=
  failure() { warn "$@"; failed=1; } # something that should have worked: the computer does not restart on its own
  die()  { printf '\033[1;31m  x %s\033[0m\n' "$*" >&2; exit 1; }

  (( EUID != 0 )) || die "Run it as your normal user, without sudo. It asks for the password itself."
  command -v apt-get >/dev/null || die "This script is for Ubuntu and Debian."
  banner
  command -v gnome-shell >/dev/null || die "GNOME Shell is not installed. Kubuntu, Xubuntu and Ubuntu Server need: sudo apt install ubuntu-desktop"
  [[ -n ${DBUS_SESSION_BUS_ADDRESS:-} ]] || die "Open a terminal inside the desktop session and run it there."

  shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1)
  data=$HOME/.local/share
  login_theme=/usr/share/gnome-shell/theme/Yaru/gnome-shell-theme.gresource
  debian_theme=/usr/share/gnome-shell/gnome-shell-theme.gresource
  debian_stock=$debian_theme.bonpland-stock
  dash_to_dock=dash-to-dock@micxgx.gmail.com
  flatpak_theme=org.gtk.Gtk3theme.MacTahoe
  style_service=$HOME/.config/systemd/user/bonpland-style.service
  phone=gsconnect@andyholmes.github.io
  phone_ports=$data/bonpland/phone-ports
  notes_app=top.eyver.bonpland.Notes
  notes_program=/usr/local/share/bonpland-notes
  notes_profile=/etc/apparmor.d/bonpland-notes
  notes_menu=$HOME/.config/global-menu/shortcuts/apps/bonpland-notes.json
  notes_before=$data/bonpland/text-editor # the application that opened text before Notes
  photos_app=top.eyver.bonpland.Photos
  photos_program=/usr/local/share/bonpland-photos
  photos_profile=/etc/apparmor.d/bonpland-photos
  photos_menu=$HOME/.config/global-menu/shortcuts/apps/bonpland-photos.json
  # What the last install left, to tell it from what the user changed: its settings, its extensions and the options of the theme.
  last=$data/bonpland/last
  setup=$data/bonpland/bonpland-setup # stays there for --restore, which has no copy of the sources
  scroll_program=/usr/local/libexec/bonpland-scroll
  scroll_service=/etc/systemd/system/bonpland-scroll.service
  scroll_files=$data/bonpland/files-enabled # the module of Files is for every user of the computer, and works for those who have this
  scroll_files_python=$data/nautilus-python/extensions/bonpland-files.py # of older versions
  scroll_mark=X-Bonpland-Scroll=true
  # Settings with our part of its Appearance page: this one goes before Ubuntu's, which stays as it is.
  appearance_program=/usr/local/bin/gnome-control-center
  appearance_module=/usr/local/lib/bonpland/settings/libbonpland-appearance.so
  appearance_service=/usr/local/share/dbus-1/services/org.gnome.Settings.service
  firefox_scroll='user_pref("general.autoScroll", true); // bonpland'
  chromium='^Exec=.*(google-chrome|com\.google\.Chrome|[Cc]hromium(-browser)?( |$)|brave|microsoft-edge|com\.microsoft\.Edge|vivaldi)' # the browsers made from it
  [[ ${1:-} != --restore ]] || { restore; exit; }
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  update=
  if [[ ${1:-} == --update ]]; then
    [[ -n $(first_backup) ]] || die "There is nothing to update: run the install line first."
    update=1; shift
    if (( $# == 0 )) && [[ -s $last/options ]]; then mapfile -t options < "$last/options"; set -- "${options[@]}"; fi
    remember_last
  fi

  # Runs a noisy upstream script quietly. stdin is closed because it may be this very script;
  # The theme installer aborts on a terminal it cannot animate, and on Ubuntu 25.10 "logname" can give it no user.
  quiet() { ${as_root:-} env TERM=xterm SUDO_USER="$(id -un)" bash "$@" </dev/null >"$work/log" 2>&1 || { failure "${1##*/} failed (code $?):"; tail -30 "$work/log" >&2; return 1; }; }

  steps=0 total=8
  [[ ${BONPLAND_SKIP_CHROME:-0} != 1 ]] || total=7
  apt_get update -qq
  copied=
  [[ -n $(first_backup) ]] || copy_system

  step "Installing packages (GNOME $shell)"
  apt_get install -y -qq git curl unzip sassc procps psmisc dconf-cli \
    libglib2.0-bin libglib2.0-dev-bin libxml2-utils gtk-update-icon-cache imagemagick file librsvg2-common \
    gnome-tweaks gnome-shell-extension-manager gnome-sushi gnome-characters gnome-calculator gnome-calendar gir1.2-gtop-2.0 >/dev/null

  source=${BONPLAND_SOURCE:-$work/bonpland} # the tests use their own copy
  [[ -d $source ]] || git clone -q --depth 1 https://github.com/eyverop/bonpland.git "$source"
  native_program bonpland-setup || die "Could not obtain a verified copy of the setup program. Nothing was changed."
  install -D -m 755 "$work/bonpland-setup" "$setup.new"
  mv -f "$setup.new" "$setup"

  backup=$data/bonpland/backup-$(date +%Y%m%d-%H%M%S)
  step "Saving your current settings in $backup"
  mkdir -p "$backup"
  dconf dump / > "$work/dconf.ini" # a failed dump must not leave an empty file, which would restore as "all defaults"
  mv "$work/dconf.ini" "$backup/"
  [[ ! -d $HOME/.config/gtk-4.0 ]] || cp -a "$HOME/.config/gtk-4.0" "$backup/"
  mkdir "$backup/flatpak"
  [[ ! -e $data/flatpak/overrides/global ]] || cp -a "$data/flatpak/overrides/global" "$backup/flatpak/"

  step "Installing the GNOME extensions"
  extensions=()
  add_extension user-theme@gnome-shell-extensions.gcampax.github.com
  add_extension blur-my-shell@aunetx
  # macOS: the blue selection under the pointer. It goes here because the style of an extension always wins over the theme.
  patch_extension blur-my-shell@aunetx stylesheet.css '$a\
.bms-popup-background-dark .kiwi-main-menu .popup-menu-content { background-color: rgba(22, 22, 26, 0.38) !important; }\
.bms-popup-background-dark .popup-menu-content .popup-menu-item:hover, .bms-popup-background-dark .popup-menu-content .popup-menu-item:focus,\
.bms-popup-background-light .popup-menu-content .popup-menu-item:hover, .bms-popup-background-light .popup-menu-content .popup-menu-item:focus {\
  color: white !important; background-color: #007aff !important; border-radius: 8px; }\
.bms-popup-background-dark .quick-settings .quick-slider, .bms-popup-surface-dark .quick-settings .quick-slider { background-color: rgba(255, 255, 255, 0.1) !important; }\
.bms-popup-background-light .quick-settings .quick-slider, .bms-popup-surface-light .quick-settings .quick-slider { background-color: rgba(255, 255, 255, 0.34) !important; }\
.bms-popup-background-dark .calendar .calendar-day.calendar-today, .bms-popup-background-light .calendar .calendar-day.calendar-today,\
.bms-popup-background-dark .calendar .calendar-day.calendar-today:hover, .bms-popup-background-light .calendar .calendar-day.calendar-today:hover,\
.bms-popup-background-dark .calendar .calendar-day.calendar-today:selected, .bms-popup-background-light .calendar .calendar-day.calendar-today:selected { background-color: #ff3b30 !important; color: white !important; }\
.bms-popup-background-dark .calendar .calendar-month-header .calendar-month-label, .bms-popup-background-light .calendar .calendar-month-header .calendar-month-label { color: #ff453a !important; font-weight: bold; }\
.bms-popup-background-light .switcher-list { background-color: rgba(236, 236, 240, 0.62) !important; border: 1px solid rgba(0, 0, 0, 0.1) !important; }'
  add_extension search-light@icedman.github.com icedman/search-light
  # Closing it moves the focus, which closes it again halfway and crashes GNOME Shell (icedman/search-light#166): stop listening first.
  patch_extension search-light@icedman.github.com extension.js '/^    this\._release_ui();$/{N;s/^\(.*\)\n\(    this\._remove_events();\)$/\2\n\1/}'
  patch_extension search-light@icedman.github.com extension.js "s/icon.style = '/&icon-size: 15px; /" # as small as the other icons of the bar
  add_extension dash2dock-lite@icedman.github.com icedman/dash2dock-lite
  # macOS: the lamp ends in the middle of the icon and as wide as it, not in a point at the edge of the screen. Calendar: red day over a black date.
  patch_extension dash2dock-lite@icedman.github.com integrations.js "/case 'bottom':/,/break;/{s/y = \(dock.*\);/y += ofs; h = Math.max(0, \1 - y);/;s/x += ofs;/w = 2 * ofs;/}"
  patch_extension dash2dock-lite@icedman.github.com extension.js 's/x += (sz \/ 2) \*/w = sz */; s/\/\/ y += sz\/2;/y += w \/ 2; h = Math.max(0, h - w \/ 2);/' # the same on GNOME 42
  patch_extension dash2dock-lite@icedman.github.com apps/calendar.js "s/day_color = '#000000'/day_color = '#ff0000'/; s/date_color = '#ff0000'/date_color = '#000000'/; s/^\( *\)16\(,\?\)$/\124\2/; s/DejaVuSans/SF Pro Display/"
  # The theme has the Apps icon of macOS, but the dock asks for the outline, dark dots over the dark dock.
  patch_extension dash2dock-lite@icedman.github.com animator.js "s/let icon_name = icon._icon.icon_name;/let icon_name = icon._icon.icon_name?.replace(\/^view-app-grid.*\/, 'view-app-grid');/"
  add_extension compiz-alike-magic-lamp-effect@hermes83.github.com
  # On GNOME 42 it hides its object, and Dash2Dock cannot tell it where the icon is.
  patch_extension compiz-alike-magic-lamp-effect@hermes83.github.com extension.js 's/^function init() {}/function init() { return new CompizMagicLampEffectExtension(); }/; s/\(dashIcon = .*y: \)\(monitor.*\), width: 0, height: 0}/\1transformed_position[1], width: 0, height: \2 - transformed_position[1]}/'
  patch_extension compiz-alike-magic-lamp-effect@hermes83.github.com extension.js '/this.icon.y = .*iconMonitor.height/{N;s/.*/if (this.icon.y + this.icon.height < this.iconMonitor.height - 1) this.icon.height = this.iconMonitor.height - this.icon.y - this.icon.height \/ 2;/}' # Ubuntu Dock gives the whole icon
  add_extension CoverflowAltTab@palatis.blogspot.com dsheeler/CoverflowAltTab
  # Without animations its closing removes what it is still using, so then it goes the short way, as after a quick Alt+Tab.
  # Version 93 (GNOME 51) goes to the window when the closing ends, if it gets there: at once, as the others do.
  patch_extension CoverflowAltTab@palatis.blogspot.com switcher.js '/gi:\/\/St/,$ {
    s/^\( \{8\}if (this\._initialDelayTimeoutId === 0\)) {$/\1 \&\& St.Settings.get().enable_animations) {/
    /^    _activateSelected/,/^    }/ {
      s/if (this\._parent === null) {/if (this._parent === null \&\& !this.isDestroyed()) {/
      /if (win) { *$/ { N; /activateSelectedWindow/! s/\n/&            this._manager.activateSelectedWindow(win);&/ }
    }
    /^    _onPreviewAnimationComplete/,/^    }/ { /activateSelectedWindow/d }
  }'
  add_extension kiwi@kemma            # clock on the right
  add_extension kiwimenu@kemma        # system menu on the left
  add_extension global-menu@unmade.space # menus of the application next to it
  # macOS: shortcuts as symbols, in its order (control, option, shift, command). The keys are the same.
  patch_extension kiwimenu@kemma src/kiwimenu.js "s/replace(\/\\\\+\/g, ' ')/replace(\/\\\\+\/g, '')/; s/setSourceAlignment(0.5)/setSourceAlignment(0)/"
  patch_extension global-menu@unmade.space accelerator.js "/'Shift'\],\$/{h;d}; /'Alt'\],\$/G; s/'Ctrl'\]/'⌃']/; s/'Alt'\]/'⌥']/; s/'Shift'\]/'⇧']/; s/'Super'\]/'⌘']/; s/join('+')/join('')/
    s/'Return'/'↩'/; s/'Escape'/'⎋'/; s/'Tab'/'⇥'/; s/'Backspace'/'⌫'/; s/'Delete'/'⌦'/; s/'Home'/'↖'/; s/'End'/'↘'/; s/'Page Up'/'⇞'/; s/'Page Down'/'⇟'/; s/'Left'/'←'/; s/'Up'/'↑'/; s/'Right'/'→'/; s/'Down'/'↓'/"
  # Its own background is a black layer over the glass; the pill of an open menu covers the whole title.
  # shellcheck disable=SC2016
  patch_extension global-menu@unmade.space appearance.js '/style += ` background-color:/d; s/let style = `-natural-hpadding/let style = `border-left-width: 0; border-right-width: 0; -natural-hpadding/'
  add_extension clipboard-indicator@tudmotu.com # Super+V
  # As in Windows, the history survives locking the screen, which turns extensions off, but not a restart: only what is pinned goes to the disk.
  # Pictures wait in the folder of the session, in memory, and what a password manager copies stays out.
  patch_extension clipboard-indicator@tudmotu.com extension.js "s/^let PRIVATEMODE .*/&\nlet remembered;/
    /^    destroy () {/a\        if (this._selectionOwnerChangedId) remembered = this.clipItemsRadioGroup.map(item => item.entry ?? {contents: item.clipContents, favorite: item.clipFavorite});
    s/return this.registry.read()/return remembered ?? this.registry.read()/; s/return readRegistry(cb)/return remembered ? cb(remembered) : readRegistry(cb)/
    /^    _favoriteToggle (/a\        if (menuItem.entry?.isImage()) this.registry.deleteEntryFile(menuItem.entry);
    /^    \(async \)\?_refreshIndicator () {/a\        if (this.selection?.get_mimetypes(Meta.SelectionType.SELECTION_CLIPBOARD).includes('x-kde-passwordManagerHint')) return;"
  # shellcheck disable=SC2016
  patch_extension clipboard-indicator@tudmotu.com registry.js 's|`${this.REGISTRY_DIR}/${entry|`${entry.isFavorite() ? `${this.REGISTRY_DIR}/` : `${GLib.get_user_runtime_dir()}/clipboard-`}${entry|; s/await file.delete_async/if (file.query_exists(null)) &/'
  # Before GNOME 50 it wrote to the disk several times at once, and what was pinned was lost when an older write ended last.
  local file; for file in utils.js registry.js; do
    patch_extension clipboard-indicator@tudmotu.com "$file" '/^ *\/\/ Write contents to file asynchronously/{
      s/.*/if (json !== written) GLib.file_set_contents(REGISTRY_PATH, json);\nwritten = json;\nreturn;/; '"$([[ $file == utils.js ]] || echo 's/REGISTRY_PATH/this.&/')"'
      }; $a\let written;'
  done
  # Its keyboard, which pastes, waits for the first paste: made while GNOME 46 starts, one start in three never ended, and no shortcut worked.
  patch_extension clipboard-indicator@tudmotu.com keyboard.js 's/^    #device;/&\n    #create;/; s/this.#device = seat/this.#create = () => seat/
    s/^    #notify (key, state) {/&\n        this.#device ??= this.#create();/; s/this.#device.run_dispose/this.#device?.run_dispose/'
  add_extension tilingshell@ferrarodomenico.com # Super+Z and the edges of the screen
  # Where the pointer drags a window to is seen before painting it: with the effect of the windows and no fast graphics card, the edges did nothing.
  patch_extension tilingshell@ferrarodomenico.com components/tilingsystem/tilingManager.js '/PRIORITY_DEFAULT_IDLE,$/{N;/_movingWindowTimerDuration/s/_IDLE,/,/}'
  # GNOME 51 has no such setting: that way of scaling is the only one there.
  patch_extension tilingshell@ferrarodomenico.com utils/ui.js 's/return mutterSettings.get_strv(/return !mutterSettings.settings_schema.has_key("experimental-features") || mutterSettings.get_strv(/'
  # Only the layouts in the menu of the window, without three more lines about the current one, and the keyboard reaches them too.
  patch_extension tilingshell@ferrarodomenico.com components/window_menu/overriddenWindowMenu.js 's/if (vacantTiles.length > [01])/if (false)/
    s/layoutsPopupMenu = new PopupMenu.PopupBaseMenuItem(/&{ hover: false, activate: false, can_focus: false }/'
  patch_extension tilingshell@ferrarodomenico.com components/snapassist/snapAssistTileButton.js "s/trackHover: true/&, canFocus: true/
    /this._btn.set_size(/a\    this._btn.connect('key-focus-in', () => this.set_hover(true)); this._btn.connect('key-focus-out', () => this.set_hover(false));"
  # The four corners of the windows that draw square ones: Chrome, Electron, GTK 3, X11. GNOME 46 or later.
  add_extension rounded-window-corners@fxgn
  add_extension gnome-ui-tune@itstime.tech
  add_extension space-bar@luchrioh
  add_extension Vitals@CoreCoding.com
  add_extension compiz-windows-effect@hermes83.github.com
  add_own_extension
  add_snip
  add_phone

  step "Building the MacTahoe theme (this is the slow part)"
  git clone -q --depth 1 https://github.com/vinceliuice/MacTahoe-gtk-theme.git "$work/theme"
  # GNOME 51: the password ends in an arrow, and the login options are a button. The theme knows neither, and drew them huge, one over the eye.
  # The desktop compiles the first file; since GNOME 48 the login screen takes the others as they are.
  local sheet; for sheet in "$work"/theme/{src/sass/gnome-shell/common/_login-dialog.scss,other/gdm/theme/gnome-shell-*.css}; do
    cat >> "$sheet" <<'CSS'

.login-dialog-prompt-entry-area StEntry:ltr { padding-right: 38px !important; }
.login-dialog-prompt-entry-area StEntry:rtl { padding-left: 38px !important; }
.login-dialog-default-button-well:ltr { margin-right: 8px; }
.login-dialog-default-button-well:rtl { margin-left: 8px; }
.login-dialog-button.next-button, .login-dialog-button.login-dialog-auth-menu-button { border: none; border-radius: 99px; color: white; box-shadow: none; }
.login-dialog-button.next-button { padding: 4px; background-color: transparent; }
.login-dialog-button.login-dialog-auth-menu-button { padding: 12px; background-color: rgba(255, 255, 255, 0.12); }
.login-dialog-button.next-button StIcon, .login-dialog-button.login-dialog-auth-menu-button StIcon { icon-size: 16px; }
CSS
  done
  quiet "$work/theme/install.sh" -t all -a normal -a alt -s standard -s nord -b "$@"
  # GTK 4 has only one place, and with every variant above it would get the first one by name: Nord, with dull window buttons.
  quiet "$work/theme/install.sh" -t blue -b -l "$@"
  # Since 26.04 Ubuntu's own theme forces a black bar with !important, over any other theme.
  cat >> "$HOME/.themes/MacTahoe-Light/gnome-shell/gnome-shell.css" <<'CSS'
#panel, #panel:overview { background-color: transparent !important; }
/* Blur my Shell darkens the menus, but not this text of the theme, which was dark on dark. */
.bms-popup-background-dark .message-list-placeholder, .bms-popup-background-transparent .message-list-placeholder { color: rgba(255, 255, 255, 0.55); }
/* The same in the application switcher. As in macOS, only the chosen application shows its name. */
.bms-popup-background-dark .switcher-list .item-box { color: rgba(255, 255, 255, 0.9); }
.bms-popup-background-dark .switcher-list .item-box .alt-tab-app { color: transparent; }
.bms-popup-background-dark .switcher-list .item-box:selected .alt-tab-app { color: rgba(255, 255, 255, 0.9); }
/* macOS: a title of the bar only lights up while its menu is open. */
#panel .panel-button:hover, #panel .panel-button:hover.clock-display .clock { box-shadow: none; }
#panel .panel-button:active, #panel .panel-button:checked, #panel .panel-button:active.clock-display .clock, #panel .panel-button:checked.clock-display .clock { box-shadow: inset 0 0 0 1000px rgba(255, 255, 255, 0.28); }
/* macOS: menus start under their title, with a thin edge, and visible separators. */
.global-menu-popup .popup-menu-content, .kiwi-main-menu .popup-menu-content { margin-left: 0; }
.kiwi-main-menu, .kiwi-recent-menu { font-size: 10.5pt; }
.bms-popup-background-dark .popup-menu-content { border: 1px solid rgba(255, 255, 255, 0.16); }
.bms-popup-background-light .popup-menu-content { border: 1px solid rgba(255, 255, 255, 0.55); }
/* The title of an open quick setting was white on a light menu. */
.bms-popup-background-light .quick-toggle-menu .header { color: rgba(0, 0, 0, 0.85); }
/* Golden Gate: round glass with a fine edge, selections inset from it. */
#panel .panel-button { border-radius: 99px; }
/* macOS: a soft shadow keeps the white bar readable over a light wallpaper. */
#panel .panel-button { text-shadow: 0 1px 3px rgba(0, 0, 0, 0.4); }
#panel .system-status-icon { icon-shadow: 0 1px 3px rgba(0, 0, 0, 0.4); }
.popup-menu-content { border-radius: 16px; padding: 6px; box-shadow: 0 10px 30px 0 rgba(0, 0, 0, 0.22); }
.popup-menu-item { border-radius: 8px; margin: 0; }
.global-menu-popup .popup-menu-item, .kiwi-main-menu .popup-menu-item { padding: 4px 10px; font-size: 10.5pt; }
.popup-menu-item:hover, .popup-menu-item:focus { background-color: #007aff; color: white; }
.popup-separator-menu-item { padding: 0; }
.popup-separator-menu-item .popup-separator-menu-item-separator { height: 1px; margin: 5px 10px; background-color: rgba(128, 128, 128, 0.28); }
.bms-popup-background-dark .popup-separator-menu-item .popup-separator-menu-item-separator { background-color: rgba(255, 255, 255, 0.16); }
/* Control Center: sliders in their own tile. The extension has the style of the switches. */
.quick-settings { border-radius: 30px !important; padding: 14px !important; }
.quick-settings-grid { spacing-rows: 10px; spacing-columns: 10px; }
.quick-settings .quick-slider { border-radius: 22px; padding: 4px 10px; box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.24); }
.quick-settings .quick-slider .slider { -barlevel-height: 6px; -slider-handle-radius: 9px; -barlevel-active-background-color: white; }
.quick-settings .icon-button { border-radius: 99px; }
.quick-toggle-menu { border-radius: 24px; }
/* Notifications and calendar, as the widgets of macOS: round cards, today in red. */
.datemenu-popover { border-radius: 28px; }
.message, .message-list .message, .notification-banner { border-radius: 20px; }
.calendar, .events-button, .world-clocks-button, .weather-button { border-radius: 20px; }
.calendar .calendar-day, .calendar .calendar-today { border-radius: 99px; }
/* Volume, application switcher, search and dialogs. */
.osd-window { border-radius: 24px; padding: 12px 18px; }
.osd-window .level { -barlevel-height: 6px; }
.switcher-list { border-radius: 30px !important; }
.switcher-list .item-box { border-radius: 18px; }
.search-entry { border-radius: 99px; }
.search-section-content, .app-folder-dialog, .modal-dialog { border-radius: 26px; }
CSS
  install_firefox_theme
  chrome=
  if [[ ${BONPLAND_SKIP_CHROME:-0} != 1 ]]; then
    step "Google Chrome · Golden Gate"
    { bash "$source/chrome/install.sh" "${update:+update}" </dev/null && { [[ ! -x /usr/bin/google-chrome-stable ]] || chrome=1; }; } || failure "Chrome setup failed. Check the messages above before restarting."
  fi
  add_scroll # after the theme, which writes user.js again
  connect_flatpak
  # Dash to Dock from extensions.gnome.org brings its own style, which hides the one of the theme.
  [[ ! -d $data/gnome-shell/extensions/$dash_to_dock ]] || quiet "$work/theme/tweaks.sh" -d || warn "Dash to Dock keeps its own style."
  install_login_theme

  step "Installing icons, cursors, wallpaper and font"
  git clone -q --depth 1 https://github.com/vinceliuice/MacTahoe-icon-theme.git "$work/icons"
  mkdir -p "$data/icons" "$data/fonts" "$data/gnome-background-properties"
  quiet "$work/icons/install.sh"
  quiet "$work/theme/wallpaper/install-gnome-backgrounds.sh"
  add_wallpaper
  local font name
  for font in sahibjotsaggu/San-Francisco-Pro-Fonts/SF-Pro-Display-{Regular,Medium,Semibold,Bold} supercomputra/SF-Mono-Font/SFMono-{Regular,Bold}; do # without them, bold text is the regular one made thicker
    name=${font##*/}.otf
    curl -fsSL --retry 3 --max-time 60 -o "$work/$name" "https://raw.githubusercontent.com/${font%/*}/master/$name" ||
      curl -fsSL --retry 4 --retry-all-errors --max-time 60 -o "$work/$name" "https://cdn.jsdelivr.net/gh/${font%/*}@master/$name" || # the same files: GitHub answers 503 at times
      { failure "The font $name could not be downloaded."; continue; }
    mv "$work/$name" "$data/fonts/$name"
  done
  fc-cache -f "$data/fonts"

  step "Installing Notes, Photos and VLC"
  add_notes
  add_photos
  add_player

  step "Applying the settings"
  settings > "$work/settings.ini"
  if [[ -n $update ]]; then
    changed_settings > "$work/changed.ini"
    dconf load / < "$work/changed.ini"
    # The setup program takes Coverflow Alt-Tab out unless it is in the list: an update asks for it where it is on.
    mapfile -t new < <({ printf '%s\n' "${extensions[@]}" | grep -vxFf "$last/extensions" || true; gsettings get org.gnome.shell enabled-extensions | grep -o 'CoverflowAltTab@palatis.blogspot.com'; } | awk '!seen[$0]++')
    enable_extensions "${new[@]}"
  else
    # What the video leaves untouched must be at its default too.
    for name in blur-my-shell coverflowalttab dash2dock-lite search-light; do dconf reset -f "/org/gnome/shell/extensions/$name/"; done
    dconf load / < "$work/settings.ini"
    enable_extensions "${extensions[@]}"
  fi
  follow_style
  add_window_style
  add_appearance
  add_calculator
  mkdir -p "$last"
  cp "$work/settings.ini" "$last/"
  { [[ -z $update ]] || cat "$last/extensions"; printf '%s\n' "${extensions[@]}"; } | sort -u > "$work/extensions"
  mv "$work/extensions" "$last/"
  { (( $# == 0 )) || printf '%s\n' "$@"; } > "$last/options"
  add_templates

  finish "$chrome"
  say "Done. Your old settings: $backup"
  echo "    Search: Ctrl+Super+Space. Snip, record, read text or pick a colour: Super+Shift+S."
  echo "    Phone: install KDE Connect on it, open it in the same network and pair it with this computer."
  [[ -z $copied ]] || echo "    If the desktop does not start: Ctrl+Alt+F3, and there: sudo timeshift --restore"
  restart_computer
}

look() { # How much the terminal can show: plain text, 256 colours or all of them. "curl | bash" still writes to the terminal.
  local columns
  ui=plain
  [[ -t 1 && -z ${NO_COLOR+x} && ${TERM:-dumb} != dumb ]] || return 0
  columns=$({ stty size </dev/tty; } 2>/dev/null | cut -d' ' -f2) || true
  (( ${columns:-${COLUMNS:-80}} >= 60 )) || return 0
  [[ ${LC_ALL:-${LC_CTYPE:-${LANG:-}}} == *[Uu][Tt][Ff]?(-)8* ]] || return 0 # the blocks need it
  ui=256
  [[ ${COLORTERM:-} != @(truecolor|24bit) ]] || ui=full
}

gradient() { # TEXT [LENGTH]: each column with its own colour, from the blue of the evening to amber. LENGTH is that of the whole gradient.
  local text=$1 n=${2:-${#1}} i t k f c out=
  local stops=("110 156 255" "178 142 240" "255 134 148" "255 190 104") few=(69 105 141 177 211 210 216 222)
  for (( i = 0; i < ${#text}; i++ )); do
    c=${text:i:1}
    if [[ $c == ' ' ]]; then out+=' '; continue; fi
    if [[ $ui == full ]]; then
      t=$(( n > 1 ? i * 299 / (n - 1) : 0 )) k=$(( t / 100 )) f=$(( t % 100 ))
      local from to
      read -ra from <<<"${stops[k]}"; read -ra to <<<"${stops[k + 1]}"
      out+=$'\e'"[38;2;$(( from[0] + (to[0] - from[0]) * f / 100 ));$(( from[1] + (to[1] - from[1]) * f / 100 ));$(( from[2] + (to[2] - from[2]) * f / 100 ))m$c"
    else
      out+=$'\e'"[38;5;${few[i * 8 / n]}m$c"
    fi
  done
  printf '%s\e[0m' "$out"
}

banner() {
  local line
  look
  if [[ $ui == plain ]]; then
    printf '\n  BONPLAND  /  Golden Gate\n  The look of macOS on Ubuntu and Debian, with one line.\n'
    return 0
  fi
  echo
  for line in '██▀▀█▄ ▄█▀▀█▄ ██▄ ██ ██▀▀█▄ ██     ▄█▀▀█▄ ██▄ ██ ██▀█▄ ' \
    '██▄▄█▀ ██  ██ ███▄██ ██  ██ ██     ██  ██ ███▄██ ██  ██' \
    '██  ██ ██  ██ ██ ███ ██▀▀▀  ██     ██▀▀██ ██ ███ ██  ██' \
    '██▄▄█▀ ▀█▄▄█▀ ██  ██ ██     ██▄▄▄▄ ██  ██ ██  ██ ██▄█▀ '; do
    printf '    %s\n' "$(gradient "$line" 55)"
  done
  printf '    %s\n' "$(gradient '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')"
  printf '    \e[1mGolden Gate\e[0m\e[2m · your desktop, with the look of macOS\e[0m\n'
  printf '    \e[2mTheme, dock, menu bar, wallpaper, Notes and Chrome.\e[0m\n'
}

step() { # A header with how far the installation is.
  local width=24 filled bar
  steps=$(( steps + 1 ))
  if [[ ${ui:-plain} == plain ]]; then printf '\n==> [%d/%d] %s\n' "$steps" "$total" "$*"; return 0; fi
  filled=$(( width * steps / total ))
  (( filled <= width )) || filled=$width
  printf -v bar '%*s' "$filled" ''
  printf '\n  %s' "$(gradient "${bar// /━}" "$width")"
  printf -v bar '%*s' $(( width - filled )) ''
  printf '\e[2m%s  %d/%d\e[0m\n  \e[1m%s\e[0m\n' "${bar// /─}" "$steps" "$total" "$*"
}

finish() { # CHROME (1 when it was installed): what there is now.
  local item items=("Golden Gate theme and wallpaper, light and dark" "Menu bar, dock, Control Center and search" "Notes")
  ! command -v vlc >/dev/null || items+=("VLC")
  [[ $1 != 1 ]] || items+=("Google Chrome")
  if [[ $ui == plain ]]; then
    printf '\n==> Installed\n'
    printf '    - %s\n' "${items[@]}"
    return 0
  fi
  printf '\n  %s\n' "$(gradient '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━')"
  printf '  \e[1mYour desktop is ready.\e[0m\n\n'
  for item in "${items[@]}"; do printf '  %s %s\n' "$(gradient '•')" "$item"; done
}

add_wallpaper() { # Our own drawing (wallpaper/render.py), light and dark, also listed in Settings.
  local dir=$data/backgrounds/bonpland
  install -D -m 644 -t "$dir" "$source"/wallpaper/bonpland-{light,dark}.jpg
  sed "s|@DIR@|$dir|" "$source/wallpaper/bonpland.xml" > "$data/gnome-background-properties/bonpland.xml"
}

restart_computer() { # Only when everything worked and someone is looking. It is a normal restart: an application with unsaved work can stop it.
  local left
  [[ -z $failed ]] || { warn "Something above failed, so the computer does not restart on its own. Restart it to see the rest."; return 0; }
  [[ -t 1 && -z ${BONPLAND_NO_RESTART:-} ]] || { echo "    Restart the computer to see it."; return 0; } # debian-gnome.py still has work to do
  trap 'printf "\n    Not restarting. Restart when you want to see it.\n"; exit 0' INT
  for (( left = 20; left > 0; left-- )); do
    printf '\r    Restarting in %2d seconds. Save your work, or press Ctrl+C to do it later. ' "$left"
    sleep 1
  done
  trap - INT
  echo
  systemctl reboot || warn "The computer did not restart. Do it yourself to see the changes."
}

first_backup() { find "$data/bonpland" -maxdepth 1 -name 'backup-*' 2>/dev/null | sort | head -1 || true; }

# Just after the computer starts, PackageKit and the automatic updates use apt too, and apt gives up at once.
# Its own option to wait, DPkg::Lock::Timeout, leaves out the lists and the downloads.
apt_get() {
  local said code waiting='' end=$(( SECONDS + 600 ))
  said=$(mktemp)
  while :; do
    code=0
    sudo DEBIAN_FRONTEND=noninteractive apt-get "$@" </dev/null 2>"$said" || code=$?
    if (( code == 0 || SECONDS > end )) || ! grep -qE '/var/(lib/(dpkg|apt/lists)|cache/apt/archives)/lock' "$said"; then break; fi
    [[ -n $waiting ]] || echo "  Another program is installing or looking for updates. Waiting for it, 10 minutes at most." >&2
    waiting=1
    sleep 5
  done
  cat "$said" >&2; rm -f "$said"
  return "$code"
}
export -f apt_get # for chrome/install.sh

copy_system() { # A restore point of the whole system, before the first change. The files of the users, in /home, are not in it.
  local root type used free home=0 need options=(--create --scripted --comments "Before bonpland")
  read -r root type < <(findmnt -no SOURCE,FSTYPE /)
  [[ $root == /dev/* ]] || { warn "No copy of the system: Timeshift does not work with this kind of disk ($type)."; return 0; }
  # Someone who already uses Timeshift keeps their own disk, and Btrfs with the names of Ubuntu needs no room.
  if [[ ! -e /etc/timeshift/timeshift.json && ! -e /etc/timeshift.json && $root != *'[/@]' ]]; then
    read -r used free < <(df -B1 --output=used,avail / | tail -1)
    [[ $(df --output=source /home | tail -1) != "$(df --output=source / | tail -1)" ]] || home=$(sudo du -sxB1 /home 2>/dev/null | cut -f1)
    need=$(( used - home + 5 * 1024 ** 3 )) # and what this script installs
    (( free > need )) || { warn "No copy of the system: it needs $(numfmt --to=iec "$need") free and there are $(numfmt --to=iec "$free")."; return 0; }
    options+=(--rsync --snapshot-device "${root%%[*}") # on its own it takes the first partition, which can be /boot
  fi
  say "Copying the whole system with Timeshift, to be able to go back (several minutes)"
  # Twice: on one test machine Timeshift once said "Backup location not mounted" about the disk that was running. Cause unknown.
  { apt_get install -y -qq timeshift && { sudo timeshift "${options[@]}" || { sleep 5; sudo timeshift "${options[@]}"; }; }; } </dev/null >"$work/log" 2>&1 || true
  [[ $(sudo timeshift --list --scripted 2>/dev/null </dev/null) == *"Before bonpland"* ]] || { failure "The copy of the system failed:"; tail -15 "$work/log" >&2; return 0; }
  copied=1
}

restore() { # Leaves everything as the oldest backup, the one from before the first install.
  local profile
  backup=$(first_backup)
  [[ -n $backup && -f $backup/dconf.ini ]] || die "There is no backup in $data/bonpland."
  [[ ! -d $backup/firefox ]] || ! pidof firefox firefox-bin >/dev/null || die "Close Firefox and run this again."
  say "Restoring $backup"
  if [[ -e $debian_stock ]]; then
    restore_debian_login || die "Could not restore the packaged Debian login theme. The active theme is still in place."
  fi
  # Only if it is not Ubuntu's own file. It comes from the package because Ubuntu may have been updated since.
  [[ $(dpkg --verify yaru-theme-gnome-shell 2>/dev/null) != *"$login_theme"* ]] || restore_login_theme
  systemctl --user disable --now "${style_service##*/}" 2>/dev/null || true
  rm -rf "$style_service" "$data/bonpland/style.sh" "$data/bonpland/widgets.json" "$last"
  remove_notes
  remove_photos
  remove_templates
  if [[ -x $setup ]]; then "$setup" icons --remove
  elif [[ -f $data/bonpland/icons.py ]]; then python3 "$data/bonpland/icons.py" --remove # of older versions
  fi || warn "The icons of Settings could not be taken out."
  rm -f "$data/bonpland/icons.py"
  rm -rf "$data/backgrounds/bonpland" "$data/gnome-background-properties/bonpland.xml"
  [[ ! -f $data/bonpland/chrome/restore.sh ]] || bash "$data/bonpland/chrome/restore.sh"
  rm -f "$setup"
  remove_scroll
  remove_appearance
  local launcher=$data/applications/org.gnome.Calculator.desktop
  if grep -qsxF '# bonpland calculator' "$launcher"; then rm -f "$launcher"; fi
  rm -f "$data/bonpland/calculator"
  dconf reset -f /
  dconf load / < "$backup/dconf.ini"
  remove_phone
  rm -rf "$HOME/.config/gtk-4.0"
  [[ ! -d $backup/gtk-4.0 ]] || cp -a "$backup/gtk-4.0" "$HOME/.config/"
  if [[ -d $backup/firefox ]]; then
    while read -r profile; do rm -rf "${HOME:?}/$profile/"{user.js,chrome}; done < <(cd "$backup/firefox" && find . -type d -name '*default*' -prune)
    cp -a "$backup/firefox/." "$HOME/"
  fi
  if [[ -d $backup/flatpak ]] && command -v flatpak >/dev/null; then
    rm -f "$data/flatpak/overrides/global"
    [[ ! -e $backup/flatpak/global ]] || cp -a "$backup/flatpak/global" "$data/flatpak/overrides/"
    for profile in Dark-solid Light-solid Dark-solid-pink; do # the pink one is from older versions of this script
      ! flatpak info --user "$flatpak_theme-$profile" >/dev/null 2>&1 || flatpak uninstall --user -y "$flatpak_theme-$profile"
    done
  fi
  local style=$data/gnome-shell/extensions/$dash_to_dock/stylesheet.css
  [[ ! -e $style.bak ]] || mv -f "$style.bak" "$style"
  say "Done. Log out and back in to see it."
}

supports() { # DIR: does the extension declare the running GNOME version?
  "$setup" fits "$1/metadata.json" "$shell"
}

add_extension() { # UUID [GITHUB_REPO used when extensions.gnome.org has no build for this GNOME]
  local dir=$work/$1
  [[ -z $update || -d $data/gnome-shell/extensions/$1 ]] || ! grep -qxF "$1" "$last/extensions" || return 0 # the user removed it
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

add_own_extension() { # What no other extension does. GNOME 42 loads extensions in another way, and keeps its own look here.
  (( shell >= 45 )) || return 0
  rm -rf "$data/gnome-shell/extensions/bonpland@eyverop"
  mkdir -p "$data/gnome-shell/extensions"
  cp -r "$source/extension" "$data/gnome-shell/extensions/bonpland@eyverop"
  glib-compile-schemas "$data/gnome-shell/extensions/bonpland@eyverop/schemas"
  extensions+=(bonpland@eyverop)

  # Keep the desktop tools out of the lock screen. Only this style runs there.
  local lock=bonpland-lock@eyverop
  supports "$source/lock" || return 0
  [[ -z $update || -d $data/gnome-shell/extensions/$lock ]] || ! grep -qxF "$lock" "$last/extensions" || return 0
  mkdir -p "$data/gnome-shell/extensions/$lock"
  install -m 644 -t "$data/gnome-shell/extensions/$lock" "$source/lock/"{extension.js,metadata.json,stylesheet.css}
  extensions+=("$lock")
}

add_snip() { # What the snipping bar needs: a text reader that knows the language of the user, and what GNOME records the screen with.
  (( shell >= 45 )) || return 0
  local language packages=(gjs gstreamer1.0-pipewire gstreamer1.0-plugins-good tesseract-ocr tesseract-ocr-eng)
  language=$(locale lang_term) # spa, fra... and nothing for C
  [[ $language != zho ]] || { language=chi-sim; [[ ${LC_ALL:-${LANG:-}} != *_@(TW|HK)* ]] || language=chi-tra; }
  ! apt-cache show "tesseract-ocr-${language:-none}" >/dev/null 2>&1 || packages+=("tesseract-ocr-$language")
  apt_get install -y -qq "${packages[@]}" >/dev/null || failure "The snipping bar cannot read text or record."
}

add_phone() { # GSConnect speaks with the KDE Connect application: files, notifications and clipboard.
  local dir=$data/gnome-shell/extensions/$phone packages=(gjs openssl openssh-client gvfs-backends gir1.2-gtk-3.0 gir1.2-atspi-2.0)
  ! command -v kdeconnect-cli >/dev/null || { warn "GSConnect skipped: KDE Connect is installed, and both use the same ports."; return 0; }
  # "Send to" in the menu of Files. shortcut: not on GNOME 46, where python3-nautilus ends Files, until Ubuntu 24.04 repairs it.
  (( shell == 46 )) || packages+=(python3-nautilus)
  apt_get install -y -qq "${packages[@]}" >/dev/null || { failure "The phone cannot be connected."; return 0; }
  add_extension "$phone"
  [[ -d $dir ]] || return 0
  # Each phone has its own settings, made when it is paired, so sharing the clipboard has to be the default.
  patch_extension "$phone" schemas/org.gnome.Shell.Extensions.GSConnect.gschema.xml '/Plugin\.Clipboard"/,/<\/schema>/s/false/true/'
  glib-compile-schemas "$dir/schemas"
  mkdir -p "$data/dbus-1/services" # GSConnect writes its service here at login, and the bus only watches folders that already exist
  open_phone_ports
}

open_phone_ports() { # Only in a firewall that is on, and only what was closed is written down, to close it again.
  local protocol
  [[ -z $update || ! -e $phone_ports ]] || return 0 # an update leaves closed what the user closed
  [[ -x /usr/sbin/ufw && $(sudo env LC_ALL=C ufw status) == "Status: active"* ]] || return 0
  for protocol in tcp udp; do
    [[ $(sudo env LC_ALL=C ufw allow "1714:1764/$protocol") != *"Rule added"* ]] || echo "$protocol" >> "$phone_ports"
  done
}

remove_phone() { # After the settings are back: someone who already had GSConnect keeps it.
  local protocol
  if [[ -e $phone_ports ]]; then
    for protocol in $(<"$phone_ports"); do sudo ufw delete allow "1714:1764/$protocol" >/dev/null || warn "Port 1714:1764/$protocol is still open in the firewall."; done
    rm "$phone_ports"
  fi
  [[ $(dconf read /org/gnome/shell/enabled-extensions) != *"$phone"* ]] || return 0
  # What GSConnect writes outside its folder. Without the first one nothing can start it again.
  rm -f "$data"/{dbus-1/services/org.gnome.Shell.Extensions.GSConnect.service,applications/org.gnome.Shell.Extensions.GSConnect{,.Preferences}.desktop,nautilus-python/extensions/{,__pycache__/}nautilus-gsconnect*,nemo-python/extensions/nemo-gsconnect.py}
  rmdir "$data/nautilus-python/extensions/__pycache__" 2>/dev/null || true
  for _ in 1 2 3 4 5 6; do pkill -u "$EUID" -f "$phone/service/daemon.js" || break; sleep 0.5; done
}

patch_extension() { # UUID FILE SED_SCRIPT: where that extension is not installed, nothing
  local file=$data/gnome-shell/extensions/$1/$2
  [[ ! -e $file ]] || sed -i "$3" "$file"
}

add_notes() { # The program is for every user of the computer; what each one writes stays in ~/.local/share/bonpland-notes.
  if ! native_program bonpland-notes; then
    failure "Could not obtain a verified copy of Notes. The previous installation was left in place."
    return 0
  fi
  apt_get install -y -qq libwebkitgtk-6.0-4 libsqlite3-0 desktop-file-utils >/dev/null || { failure "Notes was not installed."; return 0; }
  cat "$source/notes/THIRD_PARTY_LICENSES.txt" "$source/THIRD_PARTY_LICENSES.txt" > "$work/THIRD_PARTY_LICENSES.txt"
  sudo install -D -m 644 -t "$notes_program" "$source"/notes/{index.html,LICENSE} "$work/THIRD_PARTY_LICENSES.txt"
  sudo install -m 755 "$work/bonpland-notes" "$notes_program/bonpland-notes.new"
  sudo mv -f "$notes_program/bonpland-notes.new" "$notes_program/bonpland-notes"
  sudo rm -f "$notes_program"/{app,store,search}.py
  sudo rm -rf "$notes_program/__pycache__"
  sudo install -D -m 644 -t /usr/local/share/applications "$source/notes/$notes_app.desktop"
  sudo install -D -m 644 -t /usr/local/share/icons/hicolor/scalable/apps "$source/notes/$notes_app.svg"
  sudo update-desktop-database -q /usr/local/share/applications
  if [[ -e /etc/apparmor.d/abi/4.0 ]]; then # since 24.04
    sudo install -m 644 "$source/notes/apparmor" "$notes_profile"
    sudo apparmor_parser -r "$notes_profile" 2>/dev/null || echo "    Notes will open after a restart."
  fi
  install -D -m 644 "$source/notes/global-menu.json" "$notes_menu" # its menus in the top bar
  default_notes
}

opens() { LC_ALL=C gio mime "$1" 2>/dev/null | sed -n '1s/.*: //p' || true; } # TYPE: the application that opens it

default_notes() { # Text opens in Notes instead of the editor of the system. Once, and never instead of one that the user chose.
  local type before
  [[ ! -e $notes_before ]] || return 0
  for type in text/plain text/markdown; do
    before=$(opens "$type")
    case $before in '' | org.gnome.TextEditor.desktop | org.gnome.gedit.desktop | gedit.desktop) ;; *) continue ;; esac
    gio mime "$type" "$notes_app.desktop" >/dev/null || { warn "Text files keep their application."; continue; }
    echo "$type $before" >> "$work/text-editor"
  done
  touch "$work/text-editor"
  install -D -m 644 "$work/text-editor" "$notes_before"
}

add_photos() {
  local known=
  [[ -z $update || ! -e $last/photos ]] || known=1
  [[ -z $known || ( -x $photos_program/bonpland-photos && -e /usr/local/share/applications/$photos_app.desktop ) ]] || return 0
  if ! native_program bonpland-photos; then
    failure "Could not obtain a verified copy of Photos. The previous installation was left in place."
    return 0
  fi
  apt_get install -y -qq libwebkitgtk-6.0-4 curl desktop-file-utils >/dev/null || { failure "Photos was not installed."; return 0; }
  sudo install -D -m 644 -t "$photos_program" "$source/photos/index.html" "$source"/{LICENSE,THIRD_PARTY_LICENSES.txt}
  sudo install -m 755 "$work/bonpland-photos" "$photos_program/bonpland-photos.new"
  sudo mv -f "$photos_program/bonpland-photos.new" "$photos_program/bonpland-photos"
  local type before=()
  for type in image/{jpeg,png,webp,bmp,tiff,gif}; do before+=("$type $(opens "$type")"); done
  sudo install -D -m 644 -t /usr/local/share/applications "$source/photos/$photos_app.desktop"
  sudo install -D -m 644 -t /usr/local/share/icons/hicolor/scalable/apps "$source/photos/$photos_app.svg"
  sudo update-desktop-database -q /usr/local/share/applications
  for type in "${before[@]}"; do # Photos edits, and pictures still open in the viewer that they had.
    [[ -z ${type#* } || $(opens "${type% *}") != "$photos_app.desktop" || ${type#* } == "$photos_app.desktop" ]] || gio mime "${type% *}" "${type#* }" >/dev/null || true
  done
  if [[ -e /etc/apparmor.d/abi/4.0 ]]; then
    sudo install -m 644 "$source/photos/apparmor" "$photos_profile"
    sudo apparmor_parser -r "$photos_profile" 2>/dev/null || echo "    Photos will open after a restart."
  fi
  [[ -n $known && ! -e $photos_menu ]] || install -D -m 644 "$source/photos/global-menu.json" "$photos_menu"
  mkdir -p "$last"
  touch "$last/photos"

  (( shell == 42 )) || return 0 # Files still uses GTK 3 on Ubuntu 22.04.
  local modules=(/usr/lib/*/nautilus/extensions-3.0)
  local module=${modules[0]}/libbonpland-files-old.so
  [[ -z $known || ! -e $last/files-old || -e $module ]] || return 0
  if [[ -d ${modules[0]} ]] && native_program bonpland-files-old; then
    sudo install -m 644 "$work/bonpland-files-old" "$module.new"
    sudo mv -f "$module.new" "$module"
    touch "$last/files-old"
  else warn "Files could not add Edit to the menu for photos."; fi
}

add_player() { # VLC, once: an update does not bring back one that the user removed.
  local mark=$data/bonpland/vlc
  [[ -z $update || ! -e $mark ]] || return 0
  command -v vlc >/dev/null || apt_get install -y -qq vlc >/dev/null || { failure "VLC was not installed."; return 0; }
  touch "$mark"
}

remove_notes() {
  local type before
  if [[ -e $notes_before ]]; then
    while read -r type before; do
      [[ -z $before || $(opens "$type") != "$notes_app.desktop" ]] || gio mime "$type" "$before" >/dev/null || true
    done < "$notes_before"
    rm -f "$notes_before"
  fi
  rm -f "$notes_menu" "$data/bonpland/vlc"
  [[ -e $notes_program ]] || return 0
  [[ ! -e $notes_profile ]] || sudo apparmor_parser -R "$notes_profile" 2>/dev/null || true
  sudo rm -rf "$notes_program" "$notes_profile" /usr/local/share/{"applications/$notes_app.desktop","icons/hicolor/scalable/apps/$notes_app.svg"}
  sudo update-desktop-database -q /usr/local/share/applications || true
  [[ ! -e $data/bonpland-notes ]] || echo "    Your notes stay in $data/bonpland-notes."
}

remove_photos() {
  rm -f "$photos_menu"
  rm -rf "$data/bonpland-photos/models"
  [[ ! -e $data/bonpland-photos/originals ]] || echo "    Your original photos stay in $data/bonpland-photos/originals."
  [[ ! -e $photos_profile ]] || sudo apparmor_parser -R "$photos_profile" 2>/dev/null || true
  sudo rm -rf "$photos_program" "$photos_profile" /usr/local/share/{"applications/$photos_app.desktop","icons/hicolor/scalable/apps/$photos_app.svg"}
  sudo rm -f /usr/lib/*/nautilus/extensions-3.0/libbonpland-files-old.so
  sudo update-desktop-database -q /usr/local/share/applications || true
}

connect_flatpak() {
  command -v flatpak >/dev/null || return 0
  command flatpak override --user --filesystem=xdg-config/gtk-3.0 --filesystem=xdg-config/gtk-4.0
  # The theme script wants appstream-compose, gone since Ubuntu 26.10. It only writes a catalogue entry, which a theme does not need.
  appstream-compose() { :; }
  # It takes the architectures from what is installed: with an empty Flatpak there would be none, and no theme.
  flatpak() { [[ $* != "list --runtime "* ]] || command flatpak --default-arch; command flatpak "$@"; }
  export -f appstream-compose flatpak
  { apt_get install -y -qq ostree >/dev/null && quiet "$work/theme/tweaks.sh" -F -c dark -c light -o solid \
    && flatpak info --user "$flatpak_theme-Dark-solid" >/dev/null && flatpak info --user "$flatpak_theme-Light-solid" >/dev/null; } || failure "Flatpak applications keep their own theme."
}

# Debian 13 shares one resource between GDM and the desktop. MacTahoe's -g
# moves it before compiling and replaces both stylesheets. Keep every Debian
# asset and only append greeter rules. Never edit a resource mapped by Shell.
build_debian_login() {
  local original=$1 target=$2 dir=$work/greeter prefix=/org/gnome/shell/theme item name
  mkdir -p "$dir" || return 1
  gresource list "$original" > "$dir/list" || return 1
  printf '<gresources><gresource prefix="%s">\n' "$prefix" > "$dir/theme.xml" || return 1
  while IFS= read -r item; do
    name=${item#"$prefix"/}
    [[ $item == "$prefix/"* && $name =~ ^[a-zA-Z0-9_.-]+$ ]] || return 1
    gresource extract "$original" "$item" > "$dir/$name" || return 1
    printf '<file>%s</file>\n' "$name" >> "$dir/theme.xml" || return 1
  done < "$dir/list"
  for name in gnome-shell-{dark,light}.css; do
    [[ -s $dir/$name ]] || return 1
    cat >> "$dir/$name" <<'CSS' || return 1

#lockDialogGroup {
  background-color: #171412;
  background-image: url("resource:///org/gnome/shell/theme/bonpland-login.jpg");
  background-size: cover;
}
#panel.login-screen { background-color: transparent; }
.login-dialog .login-dialog-user-list-item {
  background-color: rgba(255,255,255,0.12);
  border-radius: 14px;
}
.login-dialog .login-dialog-user-list-item:focus,
.login-dialog .login-dialog-user-list-item:hover { background-color: rgba(255,255,255,0.24); }
.login-dialog StEntry {
  color: white;
  background-color: rgba(255,255,255,0.18);
  border-radius: 24px;
}
CSS
  done
  cp "$source/wallpaper/bonpland-dark.jpg" "$dir/bonpland-login.jpg" || return 1
  [[ $(file -b --mime-type "$dir/bonpland-login.jpg") == image/jpeg ]] || return 1
  echo '<file>bonpland-login.jpg</file></gresource></gresources>' >> "$dir/theme.xml" || return 1
  glib-compile-resources --sourcedir="$dir" --target="$target" "$dir/theme.xml" || return 1
  # Read the finished bundle back. Its complete contents must match the inputs.
  printf '%s/bonpland-login.jpg\n' "$prefix" >> "$dir/list" || return 1
  while IFS= read -r item; do
    gresource extract "$target" "$item" | cmp - "$dir/${item##*/}" || return 1
  done < "$dir/list"
}

replace_login_file() {
  local tmp
  tmp=$(sudo mktemp "$2.XXXXXXXX") || return 1
  if sudo install -m 644 "$1" "$tmp" && cmp -s "$1" "$tmp" && sudo mv -fT "$tmp" "$2"; then
    return 0
  fi
  sudo rm -f "$tmp"
  return 1
}

debian_diversion() {
  [[ $(dpkg-divert --truename "$debian_theme") == "$debian_stock" &&
     $(dpkg-divert --listpackage "$debian_theme") == LOCAL ]]
}

restore_debian_login() {
  debian_diversion || return 0
  # This is the package's current version, including updates since installation.
  [[ $(gresource list "$debian_stock") == */gnome-shell-dark.css* ]] || return 1
  replace_login_file "$debian_stock" "$debian_theme" || return 1
  sudo dpkg-divert --quiet --local --no-rename --divert "$debian_stock" --remove "$debian_theme" || return 1
  sudo rm -f "$debian_stock"
}

install_debian_login() {
  local original=$debian_theme
  [[ -f $debian_theme && ! -L $debian_theme ]] || return 1
  dpkg-query -L gnome-shell-common | grep -Fx "$debian_theme" >/dev/null || return 1
  if debian_diversion; then
    original=$debian_stock
  else
    [[ $(dpkg-divert --truename "$debian_theme") == "$debian_theme" &&
       ! -e $debian_stock && ! -L $debian_stock ]] || return 1
    # Do not adopt a local customization as Debian's own theme.
    [[ $(dpkg --verify gnome-shell-common) != *"$debian_theme"* ]] || return 1
  fi
  build_debian_login "$original" "$work/login.gresource" || return 1
  if [[ $original == "$debian_theme" ]]; then
    replace_login_file "$debian_theme" "$debian_stock" || return 1
    # With --no-rename the active file never disappears, even on interruption.
    sudo dpkg-divert --quiet --local --no-rename --divert "$debian_stock" --add "$debian_theme" ||
      { sudo rm -f "$debian_stock"; return 1; }
  fi
  replace_login_file "$work/login.gresource" "$debian_theme"
}

install_login_theme() {
  if [[ -x /usr/sbin/gdm3 && $shell == 48 ]] && grep -qx 'ID=debian' /etc/os-release && grep -qx 'VERSION_ID="13"' /etc/os-release; then
    if ! install_debian_login; then
      restore_debian_login || die "Could not restore the Debian theme. The existing resource is still in place."
      failure "Login screen skipped: could not safely install the Debian theme."
    fi
    return 0
  fi
  [[ -e /usr/sbin/gdm3 && -e $login_theme ]] || { warn "Login screen skipped: it is not the standard one of Ubuntu."; return 0; }
  if ! as_root=sudo quiet "$work/theme/tweaks.sh" -g -b "$source/wallpaper/bonpland-dark.jpg" -nb -nd || [[ $(gresource list "$login_theme") != */gdm.css* ]]; then
    warn "Login screen skipped: putting Ubuntu's own back."
    restore_login_theme || die "Before you restart, run: sudo apt install --reinstall yaru-theme-gnome-shell"
  fi
  sudo rm -f "$login_theme.bak" # after an update of Ubuntu this copy would be of another version
}

restore_login_theme() {
  apt_get install -y -qq --reinstall yaru-theme-gnome-shell >/dev/null
}

firefox_profiles() { # every place where the theme script looks for them
  local dir
  for dir in "$HOME"/{snap/firefox/common/.mozilla/firefox,.var/app/org.mozilla.firefox/{.,config/}mozilla/firefox,.mozilla/firefox,.config/mozilla/firefox,.librewolf,.var/app/io.gitlab.librewolf-community/.librewolf,.floorp,.var/app/one.ablaze.floorp/.floorp}/*default*; do
    [[ ! -d $dir ]] || printf '%s\n' "$dir"
  done
}

templates_folder() { # nothing when there is none: a user who does not want it has it in the home folder
  local dir
  dir=$(xdg-user-dir TEMPLATES 2>/dev/null) && [[ $(realpath -m "$dir") != "$(realpath "$HOME")" ]] && printf '%s' "$dir"
}

add_templates() { # What Files offers in New Document.
  local dir file names=("Text Document" "Word Document" "Excel Spreadsheet")
  dir=$(templates_folder) || return 0
  case ${LC_ALL:-${LC_MESSAGES:-${LANG:-}}} in
    es*) names=("Documento de texto" "Documento de Word" "Hoja de cálculo de Excel") ;;
    zh*) names=("文本文档" "Word 文档" "Excel 工作表") ;;
  esac
  mkdir -p "$dir" "$data/bonpland/templates"
  for file in "${names[0]}.txt" "${names[1]}.docx" "${names[2]}.xlsx"; do
    [[ ! -e $dir/$file && ( -z $update || ! -e $data/bonpland/templates/$file ) ]] || continue # nor one that the user deleted
    cp "$source/templates/empty.${file##*.}" "$dir/$file"
    cp "$dir/$file" "$data/bonpland/templates/" # to know later which ones are ours and still empty
  done
}

remove_templates() { # Only the ones that are still empty, and they are kept in our folder.
  local dir file
  dir=$(templates_folder) || return 0
  for file in "$data/bonpland/templates/"*; do
    ! cmp -s "$file" "$dir/${file##*/}" || mv "$dir/${file##*/}" "$file"
  done
}

native_program() { # NAME. Verify a private copy before touching any installed files.
  local name=$1 arch asset sum file
  case $(dpkg --print-architecture) in
    amd64) arch=x86_64 ;;
    arm64) arch=aarch64 ;;
    *) return 1 ;;
  esac
  asset=$name-$arch
  file=$work/$name
  if [[ -n ${BONPLAND_SOURCE:-} ]]; then
    # Both inputs come from this workflow run. A missing artifact must fail the test.
    cp "$source/dist/$asset" "$file" || return 1
    sum=$(cut -d ' ' -f1 "$source/dist/$asset.sha256") || return 1
  else
    # Pin the digest in the source tree, independently of the release assets.
    sum=$(cut -d ' ' -f1 "$source/native/$asset.sha256") || return 1
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 15 --max-time 120 \
      "https://github.com/eyverop/bonpland/releases/download/native-v2/$asset" -o "$file" || return 1
  fi
  [[ $sum =~ ^[a-f0-9]{64}$ ]] && printf '%s  %s\n' "$sum" "$file" | sha256sum --check --status
}

add_scroll() { # A click of the wheel scrolls everywhere, as in Windows. The browsers do it themselves, so that on a link it still opens a tab.
  local profile file id apps=$data/applications known=
  # An update leaves off what the user turned off since the version that brought this.
  [[ -z $update ]] || ! grep -q '^gtk-enable-primary-paste=' "$last/settings.ini" || known=1
  while read -r profile; do
    [[ -z $known ]] && ! grep -qs '"general.autoScroll"' "$profile/user.js" || continue
    [[ ! -s $profile/user.js ]] || sed -i --follow-symlinks '$a\' "$profile/user.js" # its last line may not be finished
    printf '%s\n' "$firefox_scroll" >> "$profile/user.js"
  done < <(firefox_profiles)
  mkdir -p "$apps"
  for file in {/usr/share,/var/lib/snapd/desktop,/var/lib/flatpak/exports/share,"$data/flatpak/exports/share"}/applications/*.desktop; do
    id=$apps/${file##*/}
    grep -qsE "$chromium" "$file" || continue
    [[ ! -e $id ]] || grep -q "^$scroll_mark" "$id" || continue # the user's own launcher stays as it is
    sed -E "s/^\[Desktop Entry\]\$/&\\n$scroll_mark/
      /^Exec=/{/MiddleClickAutoscroll/b;/--enable-features=/{s/--enable-features=[^ ]*/&,MiddleClickAutoscroll/;b};s/ (@@|%[UuFf])/ --enable-features=MiddleClickAutoscroll&/;t;s/\$/ --enable-features=MiddleClickAutoscroll/}" "$file" > "$work/launcher"
    cp "$work/launcher" "$id"
  done
  (( shell >= 45 )) || return 0 # the rest needs our extension
  if ! native_program bonpland-scroll; then
    failure "Could not obtain a verified scrolling service. The previous installation was left in place."
    return 0
  fi
  sudo install -D -m 755 "$work/bonpland-scroll" "$scroll_program.new"
  sudo mv -f "$scroll_program.new" "$scroll_program"
  sudo install -m 644 "$source/scroll/bonpland-scroll.service" "$scroll_service"
  sudo systemctl daemon-reload
  [[ -n $known ]] || sudo systemctl enable -q "${scroll_service##*/}"
  ! systemctl is-enabled -q "${scroll_service##*/}" || sudo systemctl restart "${scroll_service##*/}" || warn "Scrolling with the wheel button will only work in the browsers."
  # Files opens what is under a click of the wheel, and there is always something under it.
  local modules=(/usr/lib/*/nautilus/extensions-4)
  if [[ -d ${modules[0]} ]] && native_program bonpland-files; then
    # Never over the open one: Files has it in memory.
    sudo install -m 644 "$work/bonpland-files" "${modules[0]}/libbonpland-files.so.new"
    sudo mv -f "${modules[0]}/libbonpland-files.so.new" "${modules[0]}/libbonpland-files.so"
    mkdir -p "${scroll_files%/*}"
    : > "$scroll_files"
    rm -f "$scroll_files_python" "${scroll_files_python%/*}/__pycache__/bonpland-files."*
  else warn "In Files, a click of the wheel will also open the file under it."; fi
}

add_calculator() {
  local desktop=org.gnome.Calculator.desktop
  local program=$data/bonpland/calculator launcher=$data/applications/$desktop
  [[ -x /usr/bin/gnome-calculator && -f /usr/share/applications/$desktop ]] || return 0
  # Keep local launchers and sizes chosen by the user.
  if [[ -e $launcher || -L $launcher ]]; then
    [[ ! -L $launcher ]] && grep -qsxF '# bonpland calculator' "$launcher" || return 0
  fi
  if gsettings list-keys org.gnome.calculator | grep -x window-size >/dev/null &&
      [[ $(gsettings get org.gnome.calculator window-size) == '(-1, -1)' ]]; then
    gsettings set org.gnome.calculator window-size '(300, 460)'
  fi
  install -D -m 755 "$source/gtk/calculator" "$program"
  mkdir -p "$data/applications"
  # Quote the path for the desktop entry and keep the original actions and arguments.
  python3 - "$program" "/usr/share/applications/$desktop" "$launcher" <<'PY'
from pathlib import Path
import re, sys
program, source, dest = sys.argv[1:]
quoted = '"' + re.sub(r'(["\x60$\\])', r'\\\1', program).replace('\\', '\\\\').replace('%', '%%') + '"'
original = Path(source).read_text(encoding='utf-8')
entry = re.sub(r'(?m)^Exec=(?:/usr/bin/)?gnome-calculator(?= |$)', lambda _: 'Exec=' + quoted, original)
if entry != original:
    Path(dest).write_text('# bonpland calculator\n' + entry.replace('DBusActivatable=true', 'DBusActivatable=false'), encoding='utf-8')
PY
}

add_appearance() { # Liquid Glass and the look of the icons, next to the wallpaper in Settings. Without the extension, which has their settings, it adds nothing.
  local service=/usr/share/dbus-1/services/org.gnome.Settings.service
  (( shell >= 46 )) && [[ -x /usr/bin/gnome-control-center ]] || return 0
  if ! native_program bonpland-appearance; then
    failure "Settings will not show the switches of Liquid Glass."
    return 0
  fi
  sudo install -D -m 644 "$work/bonpland-appearance" "$appearance_module.new"
  sudo mv -f "$appearance_module.new" "$appearance_module"
  sudo install -D -m 755 "$source/appearance/gnome-control-center" "$appearance_program"
  [[ ! -f $service ]] || sed "s|/usr/bin/gnome-control-center|$appearance_program|" "$service" | sudo install -D -m 644 /dev/stdin "$appearance_service"
}

remove_appearance() {
  [[ ! -e $appearance_module ]] || sudo rm -rf "$appearance_program" "$appearance_service" "${appearance_module%/*}"
}

remove_scroll() {
  local profile file
  rm -f "$scroll_files" "$scroll_files_python" "${scroll_files_python%/*}/__pycache__/bonpland-files."*
  rmdir "${scroll_files_python%/*}/__pycache__" 2>/dev/null || true
  grep -ls "^$scroll_mark" "$data"/applications/*.desktop | xargs -r -d '\n' rm -f || true
  while read -r profile; do
    grep -qsxF "$firefox_scroll" "$profile/user.js" || continue
    sed -i --follow-symlinks '/^user_pref("general.autoScroll", true); \/\/ bonpland$/d' "$profile/user.js"
    # Firefox keeps its own copy. One that the user wrote stays, in both.
    grep -q '"general.autoScroll"' "$profile/user.js" || [[ ! -e $profile/prefs.js ]] || sed -i --follow-symlinks '/"general.autoScroll"/d' "$profile/prefs.js"
    [[ -s $profile/user.js ]] || rm -f "$profile/user.js"
  done < <(firefox_profiles)
  [[ -e $scroll_service ]] || return 0
  sudo systemctl disable -q --now "${scroll_service##*/}" || true
  sudo rm -f "$scroll_service" "$scroll_program" /usr/lib/*/nautilus/extensions-4/libbonpland-files.so
  sudo systemctl daemon-reload
}

install_firefox_theme() {
  local profile item saved mine=() skipped="Firefox theme skipped"
  command -v firefox >/dev/null || flatpak info org.mozilla.firefox >/dev/null 2>&1 || { warn "$skipped: Firefox is not installed."; return 0; }
  if pidof firefox firefox-bin >/dev/null; then
    printf '  Close Firefox and press Enter to theme it too... '
    { read -r </dev/tty; } 2>/dev/null || true
    ! pidof firefox firefox-bin >/dev/null || { failure "$skipped: it is open. Close it and run this again."; return 0; }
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
        failure "$skipped: could not back up $profile/$item."; return 0
      }
    done
  done < <(firefox_profiles)
  if [[ -n $update ]]; then # what the user may have changed since: the preferences and the file for their own style
    while read -r profile; do
      grep -qs legacyUserProfileCustomizations "$profile/user.js" || continue
      for item in user.js chrome/customChrome.css; do [[ ! -f $profile/$item ]] || mine+=("$profile/$item"); done
    done < <(firefox_profiles)
    (( ${#mine[@]} == 0 )) || tar -cPf "$work/firefox.tar" "${mine[@]}"
  fi
  quiet "$work/theme/tweaks.sh" -f || warn "$skipped: its installer failed (see above)."
  [[ ! -e $work/firefox.tar ]] || tar -xPf "$work/firefox.tar"
}

add_window_style() { # Settings, Files and the rest of the GTK 4 windows, as in macOS 27, and the coloured icons of Settings.
  local glass=()
  # Without Blur my Shell, or with the one of GNOME 42, which cannot round what it blurs, the sidebars stay solid.
  if (( shell >= 46 )) && [[ -d $data/gnome-shell/extensions/blur-my-shell@aunetx && $(gsettings get org.gnome.shell enabled-extensions) == *"'blur-my-shell@aunetx'"* \
    && $(gsettings get org.gnome.shell disabled-extensions) != *"'blur-my-shell@aunetx'"* ]]; then glass=(--glass); fi
  bash "$source/gtk/install.sh" "${glass[@]}" || failure "The Golden Gate style of the windows could not be added."
  rm -f "$data/bonpland/icons.py"
  "$setup" icons || failure "The icons of Settings could not be drawn."
}

follow_style() { # The theme is installed as light or dark; this makes it follow the switch of the desktop.
  local css=$HOME/.config/gtk-4.0 style
  if (( shell >= 49 )); then # GTK 4.20 can choose by itself, even in open windows
    rm "$css/gtk.css" # a link to one of them
    for style in Light Dark; do
      printf '@media (prefers-color-scheme: %s) {\n' "${style,,}"; cat "$css/gtk-$style.css"; printf '\n}\n'
    done > "$css/gtk.css"
  fi
  mkdir -p "$data/bonpland" "${style_service%/*}"
  cat > "$data/bonpland/style.sh" <<'SH'
#!/usr/bin/env bash
# From bonpland: when you switch between the light and dark styles, the MacTahoe theme and icons follow.
key() { gsettings "$1" org.gnome.desktop.interface "${@:2}"; }
follow() {
  local style=Light theme icons css=$HOME/.config/gtk-4.0
  [[ $(key get color-scheme) != *dark* ]] || style=Dark
  theme=$(key get gtk-theme | tr -d "'") icons=$(key get icon-theme | tr -d "'")
  # Only the light or dark part of the name changes, so a colour chosen in Tweaks stays.
  [[ $theme != MacTahoe-* ]] || key set gtk-theme "$(sed -E "s/-(Light|Dark)/-$style/" <<<"$theme")"
  [[ $icons != MacTahoe* ]] || key set icon-theme "$(sed -E "s/-(light|dark)$/-${style,,}/" <<<"$icons")"
  # Before GTK 4.20: windows opened from now on. Not only when it is a link, because Kiwi turns it into a file at every login.
  grep -qs prefers-color-scheme "$css/gtk.css" || ln -sf "$css/gtk-$style.css" "$css/gtk.css"
}
follow
key monitor color-scheme | while read -r _; do follow; done
SH
  cat > "$style_service" <<'UNIT'
[Unit]
Description=MacTahoe theme follows the light and dark styles (bonpland)
[Service]
ExecStart=/usr/bin/env bash %h/.local/share/bonpland/style.sh
Restart=on-failure
[Install]
WantedBy=default.target
UNIT
  { systemctl --user daemon-reload && systemctl --user enable "${style_service##*/}" && systemctl --user restart "${style_service##*/}"; } >/dev/null 2>&1 \
    || failure "The theme will not follow the light style."
}

# These values were read from the video, frame by frame, except the ones marked "macOS", which go further than it does.
# What the video does not set follows the author of the theme:
# overview, appfolder and dash-to-dock (blur-my-shell.png in the theme repository). One differs: the brightness of the panel is 0.6 there,
# but it had no effect with sigma 0. Newer versions of Blur my Shell do apply it and darken the bar.
settings() {
  cat <<INI
# Keep the workspace buttons clear of the app menus. Super+N opens the calendar,
# Super+1 to 9 belong to the dock and the window switcher owns Super+grave.
[org/gnome/shell/extensions/space-bar/behavior]
position='center'
scroll-wheel='workspaces-bar'

[org/gnome/shell/extensions/space-bar/shortcuts]
enable-activate-workspace-shortcuts=false
activate-empty-key=@as []
activate-previous-key=@as []
$(for n in {1..10}; do echo "activate-$n-key=@as []"; done)

[org/gnome/shell/extensions/vitals]
hot-sensors=['_memory_usage_']

[org/gnome/desktop/background]
picture-uri='file://$data/backgrounds/bonpland/bonpland-light.jpg'
picture-uri-dark='file://$data/backgrounds/bonpland/bonpland-dark.jpg'
picture-options='zoom'

[org/gnome/desktop/interface]
color-scheme='prefer-dark'
icon-theme='MacTahoe-dark'
cursor-theme='MacTahoe'
font-name='SF Pro Display 11'
# macOS
monospace-font-name='SF Mono 11'
font-antialiasing='grayscale'
font-hinting='none'
clock-show-weekday=true
enable-hot-corners=false
# Windows: the wheel button scrolls instead of pasting.
gtk-enable-primary-paste=false
# macOS: blue, where the video has pink and green. GNOME 47 and later take it from here, the rest from the theme.
gtk-theme='MacTahoe-Dark-solid'
accent-color='blue'

# macOS
[org/gnome/desktop/wm/preferences]
button-layout='close,minimize,maximize:'
titlebar-font='SF Pro Display Bold 11'

# Coverflow Alt-Tab takes this one, for the 3D carousel of windows of the video. Without it, a row of applications as in macOS.
# From here, the shortcuts of Windows 11. The ones that GNOME already has are not here.
[org/gnome/desktop/wm/keybindings]
switch-applications=['<Alt>Tab']
switch-applications-backward=['<Shift><Alt>Tab']
switch-windows=@as []
switch-windows-backward=@as []
panel-run-dialog=['<Alt>F2', '<Super>r']
show-desktop=['<Super>d', '<Super>m']
switch-to-workspace-left=['<Super>Page_Up', '<Super>KP_Prior', '<Super><Alt>Left', '<Control><Alt>Left', '<Super><Control>Left']
switch-to-workspace-right=['<Super>Page_Down', '<Super>KP_Next', '<Super><Alt>Right', '<Control><Alt>Right', '<Super><Control>Right']
# A new desktop: GNOME always keeps an empty one at the end.
switch-to-workspace-last=['<Super>End', '<Super><Control>d']
# Super+Z: the layouts for the window
activate-window-menu=['<Alt>space', '<Super>z']

[org/gnome/shell/keybindings]
toggle-overview=['<Super>Tab'$( (( shell >= 45 )) && [[ " ${extensions[*]} " == *' search-light@'* ]] || echo ", '<Super>s'")]
toggle-message-tray=['<Super>n']
focus-active-notification=['<Super><Shift>v']
screenshot=['<Shift>Print', '<Super>Print']
$(if (( shell >= 45 )); then
  printf '%s\n' "toggle-quick-settings=['<Super>a']" 'toggle-application-view=@as []'
  for n in {1..9}; do echo "open-new-window-application-$n=['<Super><Control>$n', '<Super><Shift>$n']"; done
else echo "show-screenshot-ui=['Print', '<Super><Shift>s']" # the snipping bar, where the own extension is not available
fi)

[org/gnome/settings-daemon/plugins/media-keys]
home=['<Super>e']
control-center=['<Super>i']
screenreader=['<Alt><Super>s', '<Super><Control>Return']

# enable_extensions adds these to the list, next to the ones of the user.
[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/bonpland-monitor]
name='System Monitor'
command='sh -c "gnome-system-monitor || resources"'
binding='<Control><Shift>Escape'

[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/bonpland-emoji]
name='Emoji'
command='gnome-characters'
binding='<Super>period'

[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/bonpland-accessibility]
name='Accessibility'
command='gnome-control-center universal-access'
binding='<Super>u'

# Super+V, the clipboard. The rest of its shortcuts are Ctrl+F8 to Ctrl+F12, which belong to the applications.
[org/gnome/shell/extensions/clipboard-indicator]
toggle-menu=['<Super>v']
clear-history=@as []
prev-entry=@as []
next-entry=@as []
history-size=25
cache-only-favorites=true
$( (( shell < 45 )) || printf '%s\n' 'private-mode-binding=@as []' display-mode=3 open-at-cursor=true paste-on-select=true {paste,show-tag,show-edit}-button=false)

[org/gnome/shell/extensions/tilingshell]
layouts-json='$(layouts)'
inner-gaps=uint32 0
outer-gaps=uint32 0
top-edge-maximize=true
quarter-tiling-threshold=uint32 15
show-indicator=false
override-alt-tab=false

# Every window, also those of the same application and of the other desktops, and the bar stays.
[org/gnome/shell/extensions/coverflowalttab]
hide-panel=false
current-workspace-only='all-currentfirst'
$( (( shell < 45 )) || echo switch-application-behaves-like-switch-windows=true)

# macOS: also when a window fills the screen, but not in full screen. libadwaita gets the same radius from gtk/base.css, at no cost.
# With an older settings-version it goes back to its own values.
[org/gnome/shell/extensions/rounded-window-corners-reborn]
settings-version=uint32 9
skip-libadwaita-app=true
global-rounded-corner-settings={'padding': <{'left': <uint32 0>, 'right': <uint32 0>, 'top': <uint32 0>, 'bottom': <uint32 0>}>, 'keepRoundedCorners': <{'maximized': <true>, 'fullscreen': <false>}>, 'borderRadius': <uint32 18>, 'smoothing': <0>, 'borderColor': <[0.5, 0.5, 0.5, 1.0]>, 'enabled': <true>}

# macOS: no Home folder on the desktop, and icons from the right
[org/gnome/shell/extensions/ding]
show-home=false
start-corner='top-right'

# macOS
[org/gnome/shell/extensions/kiwimenu]
icon=10
activity-menu-visibility=false
macos-accelerators=true
app-store-command='$(command -v snap-store >/dev/null && echo snap-store || echo gnome-software)'

# macOS
[org/gnome/shell/extensions/global-menu]
button-spacing=10
popup-corner-radius=14

[org/gnome/shell/extensions/user-theme]
name='MacTahoe-Light'

# Recent versions only convert sigma and brightness into their new format when they start from version 3.
[org/gnome/shell/extensions/blur-my-shell]
settings-version=3

# Window glass (gtk/glass.css) uses a single blurred wallpaper, even behind the active window.
# The own extension sets the colours and adds the applications that are not in the list.
[org/gnome/shell/extensions/blur-my-shell/applications]
blur=true
customize=true
sigma=48
brightness=1.0
opacity=255
dynamic-opacity=false
static-blur=true
blur-on-overview=true
corner-radius=18
corner-when-maximized=true
enable-all=false
$( (( shell < 46 )) || echo "whitelist=['org.gnome.Nautilus', 'org.gnome.Settings', 'org.gnome.tweaks', 'org.gnome.Calendar', 'org.gnome.SystemMonitor', 'net.nokyan.Resources', 'com.mattjakeman.ExtensionManager']")

[org/gnome/shell/extensions/blur-my-shell/panel]
blur=true
customize=true
static-blur=false
sigma=0
brightness=1.0
override-background=false
unblur-in-overview=false

# With the own extension, the wallpaper is behind the overview as it is.
[org/gnome/shell/extensions/blur-my-shell/overview]
blur=$( (( shell >= 45 )) && echo false || echo true)
style-components=0

# From GNOME 46 the lock screen has its own style, on the wallpaper as it is.
[org/gnome/shell/extensions/blur-my-shell/lockscreen]
blur=$( (( shell >= 46 )) && echo false || echo true)

[org/gnome/shell/extensions/blur-my-shell/appfolder]
blur=true
customize=true
sigma=30
brightness=1.0
style-dialogs=2

[org/gnome/shell/extensions/blur-my-shell/dash-to-dock]
blur=true
static-blur=$( (( shell >= 46 )) && echo false || echo true)
override-background=false
unblur-in-overview=true

# Ubuntu Dock reads this too. It is the one that stays where Dash2Dock is not available: at the bottom, as wide as its icons.
[org/gnome/shell/extensions/dash-to-dock]
apply-custom-theme=true
dock-position='BOTTOM'
extend-height=false
# Its own Super+1 to 9 do something else with Shift. Windows, and GNOME, open another window.
hot-keys=false

[org/gnome/shell/extensions/dash2dock-lite]
separator-thickness=1
edge-distance=0.66
dock-padding=1.0
border-radius=4.0
border-thickness=1
border-color=(1.0, 1.0, 1.0, 0.35)
# Neutral glass, which works over the light and the dark wallpaper.
background-color=(0.45, 0.45, 0.48, 0.32)
customize-label=true
label-border-radius=6.0
label-border-thickness=1
trash-icon=true
downloads-icon=true
animation-magnify=0.2
animation-spread=0.23
# macOS: windows shrink into their icon, icons bounce when they open, a dot under open applications, Apps, and today's date in Calendar.
lamp-app-animation=true
open-app-animation=true
apps-icon=true
apps-icon-front=true
running-indicator-style=2
calendar-icon=true

[org/gnome/shell/extensions/search-light]
border-radius=7.0
border-color=(1.0, 1.0, 1.0, 0.45)
# macOS
show-panel-icon=true
# Windows. The other one stays at Ctrl+Super+Space, and on GNOME 42 it is the only one.
$( (( shell < 45 )) || echo "secondary-shortcut-search=['<Super>s']")
INI
}

layouts() { # As in Windows 11. Each tile is x, y, width, height and the lines it shares with others, which move together.
  printf '%s\n' '[{"id": "Halves", "tiles": [{"x": 0, "y": 0, "width": 0.5, "height": 1, "groups": [1]}, {"x": 0.5, "y": 0, "width": 0.5, "height": 1, "groups": [1]}]}, {"id": "Two thirds", "tiles": [{"x": 0, "y": 0, "width": 0.6666666666666666, "height": 1, "groups": [1]}, {"x": 0.6666666666666666, "y": 0, "width": 0.3333333333333333, "height": 1, "groups": [1]}]}, {"id": "Thirds", "tiles": [{"x": 0, "y": 0, "width": 0.3333333333333333, "height": 1, "groups": [1]}, {"x": 0.3333333333333333, "y": 0, "width": 0.3333333333333333, "height": 1, "groups": [1, 2]}, {"x": 0.6666666666666666, "y": 0, "width": 0.3333333333333333, "height": 1, "groups": [2]}]}, {"id": "Half and quarters", "tiles": [{"x": 0, "y": 0, "width": 0.5, "height": 1, "groups": [1]}, {"x": 0.5, "y": 0, "width": 0.5, "height": 0.5, "groups": [1, 2]}, {"x": 0.5, "y": 0.5, "width": 0.5, "height": 0.5, "groups": [1, 2]}]}, {"id": "Quarters", "tiles": [{"x": 0, "y": 0, "width": 0.5, "height": 0.5, "groups": [1, 2]}, {"x": 0, "y": 0.5, "width": 0.5, "height": 0.5, "groups": [1, 2]}, {"x": 0.5, "y": 0, "width": 0.5, "height": 0.5, "groups": [1, 2]}, {"x": 0.5, "y": 0.5, "width": 0.5, "height": 0.5, "groups": [1, 2]}]}, {"id": "Centre", "tiles": [{"x": 0, "y": 0, "width": 0.25, "height": 1, "groups": [1]}, {"x": 0.25, "y": 0, "width": 0.5, "height": 1, "groups": [1, 2]}, {"x": 0.75, "y": 0, "width": 0.25, "height": 1, "groups": [2]}]}]'
}

remember_last() { # An install older than --update did not write it down: its settings are in the version of that time.
  mkdir -p "$last"
  # One that the user removed is still in the list of the desktop.
  [[ -e $last/extensions ]] || { ls "$data/gnome-shell/extensions"; gsettings get org.gnome.shell enabled-extensions | grep -oE "[^' ]+@[^' ]+"; } | sort -u > "$last/extensions"
  [[ ! -e $last/settings.ini ]] || return 0
  curl -fsSL --retry 5 https://raw.githubusercontent.com/eyverop/bonpland/25690e0/install.sh | sed -n '/^settings() {/,/^}/p' > "$work/before.sh"
  # shellcheck source=/dev/null
  (source "$work/before.sh"; settings) > "$work/before.ini"
  mv "$work/before.ini" "$last/settings.ini"
}

changed_settings() { # What this version sets in another way than the last one, only where the user still has the value of the last one.
  "$setup" changed "$last/settings.ini" "$work/settings.ini"
}

enable_extensions() { # Adds to the user's own extensions, pins the dock apps that exist here and sets what depends on what is installed.
  UPDATE=$update LAST=$last/settings.ini "$setup" enable "$@"
}

main "$@"
