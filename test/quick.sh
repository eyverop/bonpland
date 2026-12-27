#!/usr/bin/env bash
# TEMPORARY: only the clipboard and the layouts, without the rest of the install.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
if [[ ${1:-} == setup ]]; then
  apt-get update -qq || { sed -i -E 's#//(archive|security).ubuntu.com#//old-releases.ubuntu.com#' /etc/apt/sources.list{,.d/*} 2>/dev/null; apt-get update -qq; }
  apt-get install -y -qq --no-install-recommends sudo ca-certificates curl unzip git sassc systemd-sysv libpam-systemd dbus-user-session gnome-shell libgl1-mesa-dri libegl1 xwayland dconf-cli python3-gi libglib2.0-bin libglib2.0-dev-bin libxml2-utils librsvg2-common gir1.2-gtk-4.0 yaru-theme-gnome-shell ubuntu-settings adwaita-icon-theme fonts-dejavu-core procps >/dev/null
  apt-get install -y -qq --no-install-recommends gnome-shell-extension-ubuntu-tiling-assistant >/dev/null 2>&1 || true
  useradd -m tester; echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/tester; exit
fi
if [[ $EUID == 0 ]]; then
  for _ in $(seq 60); do [[ -S /run/dbus/system_bus_socket ]] && break; sleep 0.5; done
  systemctl is-system-running --wait || true
  loginctl enable-linger tester; bus=/run/user/$(id -u tester)
  for _ in $(seq 30); do [[ -S $bus/bus ]] && break; sleep 1; done
  exec sudo -u tester -H env -u SUDO_USER XDG_RUNTIME_DIR="$bus" DBUS_SESSION_BUS_ADDRESS="unix:path=$bus/bus" bash "$0"
fi
sed '$d' /repo/install.sh > /tmp/parts.sh; source /tmp/parts.sh
say() { echo "== $* ${SECONDS}s"; }; warn() { echo "! $*"; }; failure() { warn "$@"; }; add_snip() { :; }
shell=$(gnome-shell --version | grep -oE '[0-9]+' | head -1); data=$HOME/.local/share; work=$(mktemp -d); source=/repo
eval "$(declare -f add_extension | sed 's/^add_extension /all_extension /')"
add_extension() { case $1 in user-theme*|blur*|clipboard*|tiling*) all_extension "$@" ;; esac; }
git clone -q --depth 1 https://github.com/vinceliuice/MacTahoe-gtk-theme.git "$work/theme" & clone=$!
eval "$(sed -n '/say "Installing the GNOME ext/,/say "Building/p' /repo/install.sh | sed '$d')"
wait $clone; say theme
env TERM=xterm SUDO_USER=tester bash "$work/theme/install.sh" -t default -a normal -s standard -c light -b </dev/null >/tmp/theme.log 2>&1 || tail -20 /tmp/theme.log
ls ~/.themes; mkdir -p ~/.themes/MacTahoe-Light/gnome-shell
eval "$(sed -n "/cat >> .*MacTahoe-Light/,/^CSS/p" /repo/install.sh)"
settings | dconf load /; enable_extensions "${extensions[@]}"; say installed
[[ -e /usr/share/gnome-shell/modes/ubuntu.json ]] && export GNOME_SHELL_SESSION_MODE=ubuntu
if [[ -e /variant ]]; then # how often does GNOME Shell not finish starting?
  v=$(</variant); [[ $v != *w* ]] || dconf reset -f /org/gnome/desktop/background/
  gsettings set org.gnome.shell enabled-extensions "['user-theme@gnome-shell-extensions.gcampax.github.com', 'blur-my-shell@aunetx', 'bonpland@eyverop', 'clipboard-indicator@tudmotu.com']"
  e=~/.local/share/gnome-shell/extensions/clipboard-indicator@tudmotu.com
  [[ $v != *k* ]] || sed -i 's/^        this.#device = seat.*//; s/^    #notify (key, state) {/&\n        this.#device ??= Clutter.get_default_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);/; s/this.#device.run_dispose/this.#device?.run_dispose/' $e/keyboard.js
  [[ $v != *a* ]] || sed -i 's/^        Main.uiGroup.add_child(this._cursorActor);//' $e/extension.js
  [[ $v != *p* ]] || sed -i 's/^        Main.panel.addToStatusArea.*//' $e/extension.js
  [[ $v != *k* ]] || cat $e/keyboard.js
  stuck=0
  for n in $(seq 14); do
    gnome-shell --headless --unsafe-mode --virtual-monitor 1920x1080 >/tmp/boot.log 2>&1 & pid=$!
    for _ in $(seq 24); do sleep 0.5; grep -q "GNOME Shell started" /tmp/boot.log && break; done
    grep -q "GNOME Shell started" /tmp/boot.log || { stuck=$((stuck + 1)); gdbus call --session --timeout 5 -d org.gnome.Shell -o /org/gnome/Shell -m org.gnome.Shell.Eval '(() => { const c = Main.overview._overview.controls, l = Main.layoutManager; return ["STUCK", l._startingUp, l.uiGroup.scale_x, l.uiGroup.opacity, Main.sessionMode.hasOverview, Main.overview.visible, c.opacity, c.mapped, c.has_allocation(), c.dash.translation_y, c.layout_manager._runPostAllocation?.length, c._stateAdjustment.value, !!l._bgManagers[0]?.backgroundActor, global.stage.is_mapped(), global.window_group.has_clip].join(" "); })()' || true; }
    kill $pid; wait $pid || true
  done
  echo "BOOTS $v stuck $stuck of 14"; exit
fi
bash /repo/test/windows.sh; say tested
