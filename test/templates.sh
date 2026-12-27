#!/usr/bin/env bash
# The New Document templates, in a home of their own: languages, files of the user, and what --restore leaves.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd)
fail() { echo "FAIL: templates: $*" >&2; exit 1; }
# shellcheck disable=SC1090
source <(sed '$d' "$here/../install.sh")
HOME=$(mktemp -d); export HOME; unset XDG_CONFIG_HOME
export source=$here/.. data=$HOME/.local/share update= # for the functions of install.sh
mkdir -p "$HOME/.config"
for case in "en_US.UTF-8:Text Document.txt:Word Document.docx:Excel Spreadsheet.xlsx" "es_CO.UTF-8:Documento de texto.txt:Documento de Word.docx:Hoja de cálculo de Excel.xlsx" "zh_CN.UTF-8:文本文档.txt:Word 文档.docx:Excel 工作表.xlsx"; do
  IFS=: read -r language text word excel <<<"$case"
  echo "XDG_TEMPLATES_DIR=\"\$HOME/$language\"" > "$HOME/.config/user-dirs.dirs"
  mkdir "$HOME/$language"; echo mine > "$HOME/$language/$text"
  LC_ALL=$language add_templates 2>/dev/null
  [[ $(<"$HOME/$language/$text") == mine ]] || fail "a file of the user was replaced"
  cmp "$HOME/$language/$word" "$source/templates/empty.docx"; cmp "$HOME/$language/$excel" "$source/templates/empty.xlsx"
  echo changed >> "$HOME/$language/$excel"
  LC_ALL=$language add_templates 2>/dev/null # installing again changes nothing
  remove_templates
  [[ $(ls "$HOME/$language" | sort) == "$(printf '%s\n' "$text" "$excel" | sort)" ]] || fail "after restoring: $(ls "$HOME/$language")"
done
echo "XDG_TEMPLATES_DIR=\"\$HOME/\"" > "$HOME/.config/user-dirs.dirs"
before=$(ls "$HOME"); add_templates; [[ $(ls "$HOME") == "$before" ]] || fail "written in the home folder"
echo "ok   templates"
