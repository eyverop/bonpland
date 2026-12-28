#!/bin/bash
# Temporary. In the guest: does GNOME Shell still answer? If not, says what it is doing.
answers() { timeout 12 gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.freedesktop.DBus.Properties.Get org.gnome.Shell Mode; }
if answers; then exit 0; fi
pid=$(pgrep -u tester -x gnome-shell | tail -1)
echo "HUNG after: $1 (pid $pid)"
top -b -n 2 -d 1 -p "$pid" | tail -1
top -H -b -n 1 -p "$pid" | sed -n '7,14p'
sudo cat "/proc/$pid/wchan" "/proc/$pid/stack"
sudo timeout 60 gdb -p "$pid" -batch -ex 'bt 60' -ex 'call (void)gjs_dumpstack()' 2>&1 | grep -vE '^\[New|warning' | tail -80
sleep 1
sudo DEBUGINFOD_URLS=https://debuginfod.ubuntu.com timeout 400 gdb -p "$pid" -batch -ex 'set debuginfod enabled on' -ex 'bt 60' 2>&1 | grep -E '^#' | tail -70
journalctl -b --no-pager _COMM=gnome-shell | tail -60
exit 1
