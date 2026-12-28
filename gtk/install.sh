#!/usr/bin/env bash
# Adds the Golden Gate style of bonpland to the GTK 4 theme, between two marks. Safe to run again, and the rest of the file is left as it is.
#   bash gtk/install.sh            add or refresh
#   bash gtk/install.sh --glass    the same, with sidebars of glass, for a desktop that blurs what is behind them
#   bash gtk/install.sh --remove   take it out
set -Eeuo pipefail

here=$(cd "$(dirname "$0")" && pwd)
css=${XDG_CONFIG_HOME:-$HOME/.config}/gtk-4.0
begin='/* bonpland golden */' end='/* end bonpland golden */'

glass=${1:-}
block() { # STYLE: the colours of that style first, then base.css, then every other sheet
  local file
  printf '%s\n' "$begin"
  cat "$here/${1,,}.css" "$here/base.css"
  for file in "$here"/*.css; do
    case ${file##*/} in light.css | dark.css | base.css) ;; glass.css) [[ $glass != --glass ]] || cat "$file" ;; *) cat "$file" ;; esac
  done
  printf '%s\n' "$end"
}

strip() { # FILE: without our block. A mark without its pair is left alone, so that nothing of the user is lost.
  awk -v begin="$begin" -v end="$end" '
    $0 == begin && !held { held = 1; text = $0 ORS; next }
    held { text = text $0 ORS; if ($0 == end) held = 0; next }
    { print }
    END { if (held) printf "%s", text }
  ' "$1"
}

for style in Light Dark; do
  target=$css/gtk-$style.css
  [[ -f $target ]] || continue
  new=$(strip "$target")
  [[ ${1:-} == --remove ]] || new+=$'\n'$(block "$style")
  printf '%s\n' "$new" > "$target" # through the link, when the theme made one
done

# GTK 4.20: follow_style of install.sh made one file out of the two. Make it again, or the change is not seen.
if [[ -f $css/gtk.css && ! -L $css/gtk.css && -f $css/gtk-Light.css && -f $css/gtk-Dark.css ]] && grep -q '^@media (prefers-color-scheme: light)' "$css/gtk.css"; then
  for style in Light Dark; do
    printf '@media (prefers-color-scheme: %s) {\n' "${style,,}"; cat "$css/gtk-$style.css"; printf '\n}\n'
  done > "$css/gtk.css"
fi
