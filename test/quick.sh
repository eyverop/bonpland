#!/usr/bin/env bash
# TEMPORARY: only the scrolling, without the rest of the install.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo systemd-sysv libpam-systemd dbus-user-session gnome-shell libgl1-mesa-dri libegl1 xwayland nautilus dconf-cli python3-gi libglib2.0-bin librsvg2-common adwaita-icon-theme >/dev/null
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester; exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$0"
fi
sudo install -D /repo/scroll/bonpland-scroll /usr/local/libexec/bonpland-scroll
sudo install -m 644 /repo/scroll/bonpland-scroll.service /etc/systemd/system/
sudo systemctl daemon-reload; sudo systemctl start bonpland-scroll
mkdir -p ~/.local/share/gnome-shell/extensions; cp -r /repo/extension ~/.local/share/gnome-shell/extensions/bonpland@eyverop

# DEBUG
sed -i "s/^  _start() {/  _start() {\n    { const [x, y] = global.get_pointer(); let a = global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y); const chain = []; for (; a; a = a.get_parent()) chain.push(String(a)); console.log('bonpland-debug', x, y, Main.actionMode, !!this._indicator, chain.join(' < '), windowAt(x, y)?.get_wm_class(), windowAt(x, y)?.window_type); }/; s/^  _hide() {/  _hide() {\n    console.log('bonpland-debug hide', !!this._indicator, new Error().stack);/" ~/.local/share/gnome-shell/extensions/bonpland@eyverop/scroll.js
sudo sed -i "s/^    def start(self, factor):/    def start(self, factor):\n        print('debug start', factor, self.asked, self.asked and self.asked.held, flush=True)/; s/^    def tell(self, word):/    def tell(self, word):\n        print('debug tell', word, bool(self.client), flush=True)/" /usr/local/libexec/bonpland-scroll; sudo systemctl restart bonpland-scroll
gsettings set org.gnome.shell enabled-extensions "['bonpland@eyverop']"
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/shell.log 2>&1 &
call() { gdbus call --session --timeout 20 -d org.gnome.Shell -o "$1" -m "$2" "${@:3}"; }
for _ in $(seq 40); do [[ $(call /org/gnome/Shell org.gnome.Shell.Eval 'Main.layoutManager._startingUp' 2>/dev/null) != *false* ]] || break; sleep 1; done; sleep 4
WAYLAND_DISPLAY=wayland-0 nautilus --new-window /usr/share/doc >/dev/null 2>&1 &
sleep 8
ok=0; python3 -u /repo/test/wheel.py shell || ok=1
grep -h -A6 bonpland-debug /out/shell.log | head -60 || true; sudo journalctl -u bonpland-scroll --no-pager | grep debug | head -30 || true
grep -iE 'JS ERROR|error in extension|bonpland|CRITICAL' -A4 /out/shell.log | head -40 || true
exit $ok
