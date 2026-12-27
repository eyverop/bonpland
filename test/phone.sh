#!/usr/bin/env bash
# GSConnect on the desktop that run.sh has installed, which calls this. The phone is another user in another network inside
# this same machine, with its own GSConnect and a screen of its own: they find each other, pair and share, through the firewall.
set -Eeuo pipefail
export LANG=C.UTF-8 XDG_CURRENT_DESKTOP=ubuntu:GNOME XDG_SESSION_TYPE=wayland # as in a real session
here=$(cd "$(dirname "$0")" && pwd)
bad=0
warn() { echo "$*"; }
problem() { echo "FAIL: $*" >&2; bad=1; }
# shellcheck disable=SC1090
source <(sed '$d' "$here/../install.sh")
data=$HOME/.local/share phone=gsconnect@andyholmes.github.io; phone_ports=$data/bonpland/phone-ports # as in main()
export update=
daemon=$data/gnome-shell/extensions/$phone/service/daemon.js

sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends iproute2 ufw xvfb xclip dbus dconf-cli procps python3-gi libnotify-bin </dev/null >/dev/null
sudo useradd -m pocket
sudo mkdir -p /home/pocket/.local/share/gnome-shell/extensions
sudo cp -r "$data/gnome-shell/extensions/$phone" /home/pocket/.local/share/gnome-shell/extensions/
sudo chmod +x "/home/pocket/.local/share/gnome-shell/extensions/$phone/service/daemon.js"
sudo chown -R pocket: /home/pocket/.local
sudo ip netns add pocket
sudo ip link add desk type veth peer name eth0 netns pocket
sudo ip addr add 10.9.0.1/24 dev desk; sudo ip link set desk up
sudo ip netns exec pocket bash -c 'ip link set lo up; ip addr add 10.9.0.2/24 dev eth0; ip link set eth0 up; ip route add default via 10.9.0.1'
pocket() { sudo ip netns exec pocket sudo -u pocket -H env -C /home/pocket LANG=C.UTF-8 XDG_CURRENT_DESKTOP=GNOME DISPLAY=:9 GDK_BACKEND=x11 XDG_RUNTIME_DIR=/tmp/pocket DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/pocket/bus "$@"; }
pocket_gs() { pocket "/home/pocket/.local/share/gnome-shell/extensions/$phone/service/daemon.js" "$@"; }
desk_gs() { WAYLAND_DISPLAY=wayland-0 timeout 20 "$daemon" "$@"; }
call() { gdbus call --session --timeout 20 -d org.gnome.Shell -o "$1" -m "$2" "${@:3}"; }
ask() { call /org/gnome/Shell org.gnome.Shell.Eval "$1"; }
until_true() { # SECONDS COMMAND...
  local end=$(( SECONDS + $1 )); shift
  while ! "$@" 2>/dev/null; do (( SECONDS < end )) || return 1; sleep 0.5; done
}
shot() { call /org/gnome/Shell/Screenshot org.gnome.Shell.Screenshot.Screenshot false false "/out/phone-$1.png" >/dev/null || true; }

sudo install -d -m 700 -o pocket /tmp/pocket
pocket Xvfb :9 >/dev/null 2>&1 &
pocket dbus-daemon --session --address=unix:path=/tmp/pocket/bus --nofork >/dev/null 2>&1 &
until_true 10 sudo test -S /tmp/pocket/bus; until_true 10 test -S /tmp/.X11-unix/X9
pocket dconf write /org/gnome/shell/extensions/gsconnect/name "'Pocket'"
cat > /tmp/notifications.py <<'PY' # who shows the notifications of the phone
from gi.repository import Gio, GLib
info = Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.freedesktop.Notifications"><method name="Notify">' + ''.join(f'<arg type="{t}" direction="in"/>' for t in ('s', 'u', 's', 's', 's', 'as', 'a{sv}', 'i'))
    + '<arg type="u" direction="out"/></method><method name="CloseNotification"><arg type="u" direction="in"/></method></interface></node>')
def called(bus, sender, path, interface, method, arguments, call):
    print(method, arguments.unpack(), flush=True)
    call.return_value(GLib.Variant('(u)', (1,)) if method == 'Notify' else None)
Gio.bus_own_name(Gio.BusType.SESSION, 'org.freedesktop.Notifications', 0, lambda bus, _: bus.register_object('/org/freedesktop/Notifications', info.interfaces[0], called, None, None), None, None)
GLib.MainLoop().run()
PY
pocket python3 /tmp/notifications.py >/out/phone-told.log 2>&1 &

# Someone with the firewall on, and a rule of their own.
sudo ufw allow 22/tcp >/dev/null; sudo ufw --force enable >/dev/null
rules=$(sudo ufw status)
dbus-update-activation-environment --systemd WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP XDG_SESSION_TYPE LANG
gdbus call --session -d org.freedesktop.DBus -o /org/freedesktop/DBus -m org.freedesktop.DBus.ReloadConfig >/dev/null # the restart after the install
gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/out/phone-shell.log 2>&1 & shell_pid=$!
# Whatever stops this test, the next one needs the name of GNOME Shell on the bus.
stopped() { # CODE COMMAND
  kill "$shell_pid" 2>/dev/null || true; wait "$shell_pid" 2>/dev/null || true
  (( $1 == 0 )) || echo "FAIL: the phone stopped at: $2" >&2
}
trap 'stopped $? "$BASH_COMMAND"' EXIT
started() { [[ $(ask 'Main.layoutManager._startingUp') == *false* ]]; }
until_true 40 started || problem "GNOME Shell did not start"
ask 'Main.overview.hide()' >/dev/null || true
running() { pgrep -u "$EUID" -f "$phone/service/daemon.js" >/dev/null; }
until_true 20 running || problem "the service did not start"
pocket_gs >/out/phone-pocket.log 2>&1 &

seen() { [[ $(desk_gs --list-all) == *Pocket* ]]; }
if until_true 8 seen; then problem "the firewall is not closed, so this proves nothing"; fi
open_phone_ports
echo "firewall:"; sudo ufw status
[[ $(sort "$phone_ports" | xargs) == "tcp udp" ]] || problem "written down: $(cat "$phone_ports")"
sudo ufw delete allow 1714:1764/tcp >/dev/null; update=1 open_phone_ports
[[ $(sudo ufw status) != *1764/tcp* ]] || problem "an update opens a port that the user closed"
sudo ufw allow 1714:1764/tcp >/dev/null
open_phone_ports; [[ $(wc -l < "$phone_ports") == 2 ]] || problem "a second install writes the ports again"
refresh() { pocket gdbus call --session -d org.gnome.Shell.Extensions.GSConnect -o /org/gnome/Shell/Extensions/GSConnect -m org.gtk.Actions.Activate refresh '[]' '{}' >/dev/null; sleep 1; seen; }
until_true 30 refresh || problem "the phone is not found: $(desk_gs --list-all) / $(pocket_gs --list-all)"
desk=$(pocket_gs --list-all | cut -f1 | head -1) mobile=$(desk_gs --list-all | cut -f1 | head -1)
echo "computer $desk, phone $mobile"

asked() { [[ $(ask "Main.messageTray.getSources().flatMap(s => s.notifications).map(n => n.title).join('|')") == *Pocket* ]]; }
for try in 1 2 3; do # GSConnect loses the request if both are still connecting again after the refresh: a person asks again
  pocket_gs -d "$desk" --pair
  ! until_true 10 asked || break
  echo "the request to pair was lost, attempt $try"
done
asked || problem "nobody asks whether to pair"
sleep 1; shot pair
paired() { [[ $(desk_gs --list-devices) == *"$mobile"* && $(pocket_gs --list-devices) == *"$desk"* ]]; }
for try in 1 2 3; do # the order may hang in GSConnect: what counts is whether they are paired
  desk_gs -d "$mobile" --pair || echo "accepting did not answer, attempt $try"
  ! until_true 10 paired || break
done
paired || problem "not paired: $(desk_gs --list-all) / $(pocket_gs --list-all)"
sleep 2

copied() { pocket bash -c "printf %s '$1' | xclip -selection clipboard -i >/dev/null 2>&1"; }
has() { ask "imports.gi.St.Clipboard.get_default().get_text(imports.gi.St.ClipboardType.CLIPBOARD, (_, text) => { global.pasted = text; }); 0" >/dev/null; sleep 0.3; [[ $(ask 'global.pasted') == *"$1"* ]]; }
copied 'from the phone, añil'
until_true 10 has 'from the phone, añil' || problem "a text copied on the phone does not arrive: $(ask 'global.pasted')"
ask "imports.gi.St.Clipboard.get_default().set_text(imports.gi.St.ClipboardType.CLIPBOARD, 'from the computer, añil')" >/dev/null
arrived() { [[ $(pocket timeout 3 xclip -selection clipboard -o) == 'from the computer, añil' ]]; }
until_true 10 arrived || problem "a text copied on the computer does not arrive: $(pocket timeout 3 xclip -selection clipboard -o)"

head -c 3000000 /dev/urandom > "/tmp/foto de añil.jpg"; chmod 644 "/tmp/foto de añil.jpg"
pocket_gs -d "$desk" --share-file "/tmp/foto de añil.jpg"
until_true 20 cmp -s "/tmp/foto de añil.jpg" "$HOME/Downloads/foto de añil.jpg" || problem "a file of the phone does not arrive: $(ls -la ~/Downloads)"
desk_gs -d "$mobile" --share-file "/tmp/foto de añil.jpg"
until_true 20 sudo cmp -s "/tmp/foto de añil.jpg" "/home/pocket/Downloads/foto de añil.jpg" || problem "a file of the computer does not arrive: $(sudo ls -la /home/pocket/Downloads)"

pocket_gs -d "$desk" --notification 'Mamá' --notification-appname Messages --notification-body 'Lunch at one?'
notified() { [[ $(ask "Main.messageTray.getSources().flatMap(s => s.notifications).map(n => n.title + ' ' + (n.body ?? n.bannerBodyText)).join('|')") == *'Lunch at one?'* ]]; }
until_true 10 notified || problem "a notification of the phone does not arrive"
sleep 1; shot notification
notify-send -a Tester 'Update ready' 'from the computer' # as applications do: on GNOME 42 GSConnect only hears libnotify
told() { grep -q 'Update ready' /out/phone-told.log; }
until_true 10 told || problem "a notification of the computer does not arrive"

ask 'Main.messageTray.getSources().forEach(s => s.destroy()); (Main.panel.statusArea.quickSettings ?? Main.panel.statusArea.aggregateMenu).menu.open(false)' >/dev/null || true
sleep 2; shot menu
ask "(() => { const walk = a => { if (a.title === 'GSConnect' && a.menu) a.menu.open(false); a.get_children().forEach(walk); }; walk(Main.uiGroup); })()" >/dev/null || true
sleep 2; shot devices
ask '(Main.panel.statusArea.quickSettings ?? Main.panel.statusArea.aggregateMenu).menu.close(false)' >/dev/null || true

if dpkg -s python3-nautilus >/dev/null 2>&1; then # "Send to" in Files, which must stay open
  WAYLAND_DISPLAY=wayland-0 nautilus --new-window /tmp >/out/phone-files.log 2>&1 &
  sleep 8; pgrep -u "$EUID" -x nautilus >/dev/null || problem "Files closes with GSConnect: $(tail -5 /out/phone-files.log)"
  nautilus -q || true
fi

# --restore, with the desktop running: the settings go back, and then this.
enabled=$(gsettings get org.gnome.shell enabled-extensions)
gsettings set org.gnome.shell enabled-extensions "[]"
remove_phone
sleep 3
! running || problem "the service is still running after --restore"
[[ $(sudo ufw status) == "$rules" ]] || problem "the firewall is not as it was: $(sudo ufw status)"
gsettings set org.gnome.shell enabled-extensions "$enabled"

grep -hE 'JS ERROR|GSConnect|gsconnect' /out/phone-shell.log | sort | uniq -c | head -20 || true
kill "$shell_pid"; wait "$shell_pid" || true
sudo ufw --force disable >/dev/null
sudo pkill -u pocket || true
(( bad == 0 )) || { tail -40 /out/phone-pocket.log; journalctl --user -n 40 --no-pager | grep -i gsconnect || true; exit 1; }
echo "OK phone"
