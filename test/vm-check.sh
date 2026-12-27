#!/bin/bash
set -eu
export LC_ALL=C.UTF-8
fail=0
check() { if "$@"; then echo "PASS $*"; else echo "FAIL $*"; fail=1; fi; }
key() { gsettings get "$1" "$2" | grep -F -- "$3"; }
int=org.gnome.desktop.interface
check key "$int" gtk-theme MacTahoe-Dark-solid
check key "$int" icon-theme MacTahoe-dark
check key "$int" cursor-theme MacTahoe
check key "$int" font-name 'SF Pro Display'
check key "$int" monospace-font-name 'SF Mono'
check key org.gnome.desktop.wm.preferences button-layout 'close,minimize,maximize:'
check key org.gnome.desktop.background picture-uri-dark 'MacTahoe-night'
check key org.gnome.desktop.notifications show-banners false
check key org.gnome.system.location enabled false
check key org.gnome.shell favorite-apps org.gnome.Nautilus
check test -s "$HOME/.config/gtk-4.0/gtk.css"
check systemctl --user is-active bonpland-style.service
check pgrep -f '^/usr/lib(exec|/gnome-terminal)/gnome-terminal-server'
gnome-extensions list --enabled --details
gnome-extensions list --active > /tmp/active
for ext in kiwi@kemma kiwimenu@kemma bonpland@eyverop global-menu@unmade.space dash2dock-lite@icedman.github.com search-light@icedman.github.com blur-my-shell@aunetx compiz-alike-magic-lamp-effect@hermes83.github.com user-theme@gnome-shell-extensions.gcampax.github.com; do
  check grep -Fx "$ext" /tmp/active
done
check sudo apt-get check
for app in vlc thunderbird fastfetch ffmpeg btop htop; do check command -v "$app"; done
check dpkg-query -W synaptic
flatpak list --app
check flatpak info --system org.dupot.easyflatpak
check flatpak info --user com.brave.Browser
check flatpak info --user org.onlyoffice.desktopeditors
check flatpak info --user org.gtk.Gtk3theme.MacTahoe-Dark-solid
exit "$fail"
