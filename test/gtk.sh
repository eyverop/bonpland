#!/usr/bin/env bash
# The loader of gtk/: twice gives the same file, what the user wrote stays, and --remove leaves it as it was.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
XDG_CONFIG_HOME=$(mktemp -d); export XDG_CONFIG_HOME
trap 'rm -rf "$XDG_CONFIG_HOME"' EXIT
css=$XDG_CONFIG_HOME/gtk-4.0
mkdir "$css"
printf '/* theme light */\n' > "$css/gtk-Light.css"; printf '/* theme dark */\n' > "$css/gtk-Dark.css"
load() { bash "$here/../gtk/install.sh" "$@"; }
fail() { echo "FAIL: $*" >&2; exit 1; }

load; printf '/* mine */\n' >> "$css/gtk-Light.css"
load; cp "$css/gtk-Light.css" "$css/once"
load; cmp -s "$css/once" "$css/gtk-Light.css" || fail "not the same the second time"
[[ $(grep -c '^/\* bonpland golden \*/$' "$css/gtk-Light.css") == 1 ]] || fail "more than one block"
grep -q '^/\* mine \*/$' "$css/gtk-Light.css" || fail "the text of the user is lost"
grep -q 'bp_window #ffffff' "$css/gtk-Light.css" && grep -q 'bp_window #1e1e1e' "$css/gtk-Dark.css" || fail "colours of the other style"
grep -qx '@define-color bp_window #ffffff;' "$css/gtk-Light.css"
! grep -q 'Sidebars of glass' "$css/gtk-Dark.css" || fail "glass without asking for it"
load --glass; grep -q 'Sidebars of glass' "$css/gtk-Dark.css" || fail "no glass"
load; cmp -s "$css/once" "$css/gtk-Light.css" || fail "the glass stays"
[[ ! -e $css/gtk.css ]] || fail "it made a gtk.css"
# The one file of GTK 4.20 is made again.
for style in Light Dark; do printf '@media (prefers-color-scheme: %s) {\n' "${style,,}"; cat "$css/gtk-$style.css"; printf '\n}\n'; done > "$css/gtk.css"
load --remove
[[ $(cat "$css/gtk-Light.css") == $'/* theme light */\n\n/* mine */' || $(cat "$css/gtk-Light.css") == $'/* theme light */\n/* mine */' ]] || fail "after --remove: $(cat "$css/gtk-Light.css")"
! grep -q 'bonpland golden' "$css/gtk.css" || fail "gtk.css keeps the style"
# A mark without its pair: nothing is taken away.
printf '/* bonpland golden */\n/* keep */\n' > "$css/gtk-Dark.css"
load --remove; grep -q keep "$css/gtk-Dark.css" || fail "text after an open mark is lost"
echo "PASS: gtk loader"
