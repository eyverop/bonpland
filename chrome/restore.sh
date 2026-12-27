#!/usr/bin/env bash
# Restore the desktop choices, leaving installed packages and Chrome data alone.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
/usr/bin/python3 "$here/desktop.py" restore
