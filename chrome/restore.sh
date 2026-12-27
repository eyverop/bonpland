#!/usr/bin/env bash
# Restore the desktop choices and remove our start page, leaving installed packages and Chrome data alone.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
sudo /usr/bin/python3 "$here/system.py" remove
# The one line written before Chrome ever ran.
local_state="$HOME/.config/google-chrome/Local State"
if [[ -f $local_state && $(<"$local_state") == '{"browser":{"first_run_finished":true}}' ]]; then rm "$local_state"; fi
/usr/bin/python3 "$here/desktop.py" restore
