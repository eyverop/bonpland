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
check key org.gnome.desktop.background picture-uri-dark 'bonpland-dark.jpg'
check key org.gnome.desktop.background picture-uri bonpland-light.jpg
check key "$int" color-scheme prefer-dark
check key "$int" accent-color blue
check key org.gnome.shell favorite-apps org.gnome.Nautilus
check test -s "$HOME/.config/gtk-4.0/gtk.css"
check systemctl --user is-active bonpland-style.service
gnome-extensions list --active | sort > /tmp/active
cat /tmp/active
check test "$(wc -l < "$HOME/.local/share/bonpland/last/extensions")" -eq 13
while read -r ext; do check grep -Fx "$ext" /tmp/active; done < "$HOME/.local/share/bonpland/last/extensions"
check sudo apt-get check
for app in vlc google-chrome-stable gnome-terminal; do check command -v "$app"; done
check test -x /usr/local/share/bonpland-photos/bonpland-photos
check test -x /usr/local/share/bonpland-notes/bonpland-notes
check test -s "$HOME/.config/gtk-4.0/gtk.css"
for mime in image/png image/jpeg image/webp; do gio mime "$mime" | head -1; done >/tmp/viewers-after
check diff -u /home/tester/viewers /tmp/viewers-after
exit "$fail"
