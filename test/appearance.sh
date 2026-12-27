#!/usr/bin/env bash
# No network, root or GNOME needed. Redirect the two system paths only in the copy we load.
set -Eeuo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sed '$d
  s|/usr/bin/gnome-control-center|$settings_program|g
  s|/usr/share/dbus-1/services/org\.gnome\.Settings\.service|$settings_service|
' install.sh > "$work/functions"
# shellcheck disable=SC1091
source "$work/functions"
sudo() { "$@"; }
failure() { failed=1; }
native_program() { echo "$payload" > "$work/$1"; [[ $payload == module ]]; }

source=$PWD
settings_program=$work/gnome-control-center
settings_service=$work/org.gnome.Settings.service
printf '#!/bin/sh\n' > "$settings_program"
chmod +x "$settings_program"
echo "Exec=$settings_program --gapplication-service" > "$settings_service"
appearance_program=$work/bin/gnome-control-center
appearance_module=$work/settings/libbonpland-appearance.so
appearance_service=$work/services/org.gnome.Settings.service
absent() { [[ ! -e $appearance_program && ! -e $appearance_module && ! -e $appearance_service ]]; }

failed=0 payload=module
shell=42 add_appearance
absent
shell=46 add_appearance
[[ -x $appearance_program ]]
cmp "$source/appearance/gnome-control-center" "$appearance_program"
cmp "$work/bonpland-appearance" "$appearance_module"
grep -Fxq "Exec=$appearance_program --gapplication-service" "$appearance_service"
sha256sum "$appearance_program" "$appearance_module" "$appearance_service" > "$work/before"
shell=46 add_appearance
(( failed == 0 ))
sha256sum -c --quiet "$work/before"

payload=corrupt
shell=46 add_appearance
(( failed == 1 ))
sha256sum -c --quiet "$work/before"
remove_appearance
absent
remove_appearance
absent
