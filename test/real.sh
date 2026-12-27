#!/usr/bin/env bash
# TEMPORARY: a whole GNOME session on a virtual card, with the real libinput: mouse, service, extension, wheel and Files.
set -Eeuo pipefail
sed -i '/^XDG_/d' /etc/environment # the ones of the runner
export DEBIAN_FRONTEND=noninteractive
out=/tmp/out; mkdir -m 777 -p "$out"
apt-get update -qq
modprobe vkms || { apt-get install -y -qq "linux-modules-extra-$(uname -r)" >/dev/null; modprobe vkms; }
apt-get install -y -qq --no-install-recommends gdm3 gnome-shell gnome-session gnome-session-bin nautilus dconf-cli xwayland libgl1-mesa-dri libegl1 libinput-tools yaru-theme-icon librsvg2-common python3-nautilus adwaita-icon-theme >/dev/null
ls -l /dev/dri; cat /usr/lib/udev/rules.d/61-mutter.rules || true
sed -i '/vkms/d' /usr/lib/udev/rules.d/61-mutter.rules || true
udevadm control --reload; udevadm trigger -s drm; udevadm settle
useradd -m -s /bin/bash tester; mkdir /home/tester/many; (cd /home/tester/many; seq -f "file %g.txt" 100 600 | xargs -d "\n" touch)
uuid=bonpland@eyverop dir=/home/tester/.local/share/gnome-shell/extensions
mkdir -p "$dir"; version=$(gnome-shell --version | grep -oE '[0-9]+' | head -1); echo "GNOME $version"
export APP=nautilus OPEN=/home/tester/many
if (( version >= 49 )); then install -D scroll/bonpland-files.py /home/tester/.local/share/nautilus-python/extensions/bonpland-files.py
else apt-get install -y -qq gnome-text-editor >/dev/null; APP=gnome-text-editor OPEN=/home/tester/long.txt; seq -f 'line %g' 2000 > $OPEN; fi
 cp -r extension "$dir/$uuid"; chown -R tester: /home/tester
sudo -u tester -H env -i HOME=/home/tester USER=tester PATH=/usr/bin:/bin dbus-run-session dconf load / <<INI
[org/gnome/shell]
enabled-extensions=['$uuid']
welcome-dialog-last-shown-version='999'
[org/gnome/desktop/interface]
gtk-enable-primary-paste=false
[org/gnome/nautilus/preferences]
default-folder-viewer='list-view'
[org/gnome/desktop/screensaver]
lock-enabled=false
INI
mkdir -p /etc/systemd/user/org.gnome.Shell@.service.d
printf '[Service]\nExecStart=\nExecStart=/usr/bin/gnome-shell --unsafe-mode\n' > /etc/systemd/user/org.gnome.Shell@.service.d/unsafe.conf
printf '[daemon]\nAutomaticLoginEnable=true\nAutomaticLogin=tester\nWaylandEnable=true\n' > /etc/gdm3/custom.conf
ls /usr/share/wayland-sessions; mkdir -p /var/lib/AccountsService/users; printf '[User]\nSession=gnome\n' > /var/lib/AccountsService/users/tester
install -D scroll/bonpland-scroll /usr/local/libexec/bonpland-scroll
install -m 644 scroll/bonpland-scroll.service /etc/systemd/system/
systemctl daemon-reload; systemctl start bonpland-scroll
# DEBUG
sed -i "s/^  _start() {/  _start() {\n    { const [x, y] = global.get_pointer(); let a = global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y); const chain = []; for (; a; a = a.get_parent()) chain.push(String(a)); console.log('bonpland-debug focus', global.display.focus_window?.get_wm_class(), global.display.focus_window?.title, x, y, Main.actionMode, !!this._indicator, chain.join(' < '), windowAt(x, y)?.get_wm_class(), windowAt(x, y)?.window_type); }/; s/^  _hide() {/  _hide() {\n    console.log('bonpland-debug hide', !!this._indicator, global.display.focus_window?.get_wm_class(), global.display.focus_window?.title, new Error().stack);/" "$dir/$uuid"/scroll.js
sudo sed -i "s/^    def start(self, factor):/    def start(self, factor):\n        print('debug start', factor, self.asked, self.asked and self.asked.held, flush=True)/; s/^    def tell(self, word):/    def tell(self, word):\n        print('debug tell', word, bool(self.client), flush=True)/" /usr/local/libexec/bonpland-scroll; sudo systemctl restart bonpland-scroll
systemctl restart gdm3
cat > /tmp/real.py <<'P'
import json, os, subprocess, sys, time
sys.path.insert(0, 'test'); sys.argv = ['x', 'none']
source = open('test/wheel.py').read().split("sudo('chmod', '666', '/dev/uinput')")[0]
exec(source)
user = int(subprocess.check_output(['id', '-u', 'tester']))
def as_user(*c, **k): return subprocess.run(['sudo', '-u', 'tester', '-H', 'env', f'XDG_RUNTIME_DIR=/run/user/{user}', f'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{user}/bus', 'WAYLAND_DISPLAY=wayland-0', *c], capture_output=True, text=True, **k)
def js(code):
    r = as_user('gdbus', 'call', '--session', '--timeout', '20', '-d', 'org.gnome.Shell', '-o', '/org/gnome/Shell', '-m', 'org.gnome.Shell.Eval', f'JSON.stringify({code})')
    text = r.stdout.strip()
    if not text.startswith('(true, '): print(code[:80], r.stdout, r.stderr); return None
    text = text[7:-1]
    return json.loads(json.loads(text[1:-1] if text[0] == "'" else text)) if text not in ("''", '""') else None
def shot(name): print(as_user('gdbus', 'call', '--session', '-d', 'org.gnome.Shell', '-o', '/org/gnome/Shell/Screenshot', '-m', 'org.gnome.Shell.Screenshot.Screenshot', 'true', 'false', f'/tmp/out/{name}.png').stdout)
until(lambda: js('Main.layoutManager._startingUp') is False, 'no desktop', 60)
print('seat', open('/run/systemd/seats/seat0').read())
os.environ['HOTPLUG'] = '1'
mouse = Mouse('real mouse'); time.sleep(1)
js('[Main.overview.hide()]')
as_user('systemd-run', '--user', '--setenv=WAYLAND_DISPLAY=wayland-0', os.environ['APP'], '--new-window', os.environ['OPEN'])
window = "global.get_window_actors().find(a => /nautilus|texteditor/i.test(a.meta_window.get_wm_class() ?? '')).meta_window"
until(lambda: js(f'!!{window.replace(").meta_window", ")?.meta_window")}'), 'no Files', 40); time.sleep(4)
js(f'[{window}.activate(global.get_current_time())]'); time.sleep(1)
x, y, w, h = js(f'(r => [r.x, r.y, r.width, r.height])({window}.get_frame_rect())'); print('window', x, y, w, h)
goal = x + w * 2 // 3, y + h // 2
for _ in range(200):
    px, py = js('global.get_pointer()')[:2]
    dx, dy = goal[0] - px, goal[1] - py
    if abs(dx) < 6 and abs(dy) < 6: break
    mouse.move(int(max(-40, min(40, dx / 2))) or (dx > 0) - (dx < 0), int(max(-40, min(40, dy / 2))) or (dy > 0) - (dy < 0)); time.sleep(.03)
print('pointer', px, py, 'goal', goal)
scroll = "Main.extensionManager.lookup('bonpland@eyverop').stateObj._parts.find(p => p.constructor.name === 'Scroll')"
print('state', js("Main.extensionManager.lookup('bonpland@eyverop').state"), 'connected', js(f'!!{scroll}._connection'))
js("[!!(global.seen = {scroll: 0, motion: 0, press: 0}), global.stage.connect('captured-event', (_, e) => { const t = e.type(); if (t === imports.gi.Clutter.EventType.SCROLL) global.seen.scroll++; if (t === imports.gi.Clutter.EventType.MOTION) global.seen.motion++; if (t === imports.gi.Clutter.EventType.BUTTON_PRESS) global.seen.press++; return false; })]")
shot('1-before')
mouse.send((REL, WHEEL, -3), (REL, WHEEL_HI, -360)); time.sleep(1); shot('1b-own-wheel')
mouse.click(); time.sleep(.5); shot('2-indicator'); print('indicator', js(f'!!{scroll}._indicator'))
mouse.move(y=120); time.sleep(1.5); print('pointer while scrolling', js('global.get_pointer()')); shot('3-down')
mouse.move(y=-120); time.sleep(.3); a = 'still'; shot('4-still'); mouse.move(y=-150); time.sleep(.7); shot('5-up')
mouse.click(LEFT); time.sleep(.5); print('indicator after a click', js(f'!!{scroll}._indicator')); shot('6-after')
p = js('global.get_pointer()'); mouse.move(30, 30); time.sleep(.3); print('pointer', p, js('global.get_pointer()'))
print('events the shell saw', js('[global.seen.scroll, global.seen.motion, global.seen.press]'))
P
python3 /tmp/real.py || { journalctl -b --no-pager | grep -E 'gnome-shell|bonpland|mutter' | grep -v 'sudo\[' | tail -40; exit 1; }
journalctl -u bonpland-scroll --no-pager | grep debug; journalctl -b --no-pager | grep -A6 bonpland-debug | cut -c1-400 | head -60
journalctl -b --no-pager | grep -E 'gnome-shell.*(JS ERROR|bonpland)' | head -20 || true
