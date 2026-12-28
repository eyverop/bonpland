#!/bin/bash
set -euo pipefail
# shellcheck disable=SC2054 # QEMU takes a single comma-separated device argument.
vm=(qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 6G -display none -vga none -device virtio-vga,xres=1920,yres=1080
  -drive file=/tmp/disk.raw,format=raw,if=virtio,cache=unsafe,discard=unmap
  -nic user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:2222-:22
  -monitor unix:/tmp/monitor,server=on,wait=off -daemonize -pidfile /tmp/vmpid)
mon() { echo "$*" | socat -t 0.35 - UNIX-CONNECT:/tmp/monitor >/dev/null; }
shot() { mon "screendump /tmp/$1.ppm"; sleep 1; convert "/tmp/$1.ppm" "out/$1.png"; rm "/tmp/$1.ppm"; identify -ping -format '%f %wx%h\n' "out/$1.png"; }
appears() { # NAME BEFORE [SECONDS]: the picture NAME, once a good part of the screen is no longer as in BEFORE. Without a graphics card it takes a while
  local end=$(( SECONDS + ${3:-20} )) changed
  while shot "$1"; changed=$(compare -metric AE -fuzz 12% "out/$1.png" "out/$2.png" null: 2>&1 || true); changed=${changed%% *}; ! awk -v n="${changed:-0}" 'BEGIN { exit !(n > 200000) }'; do
    (( SECONDS < end )) || { echo "FAIL: $1 does not appear"; return 1; }
  done
  sleep 2; shot "$1" # without its animation
}
opts=(-i /tmp/vm-key -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/tmp/vm-host -o ConnectTimeout=5 -o BatchMode=yes)
guest() { ssh -p 2222 "${opts[@]}" tester@127.0.0.1 "$@"; }
gui() { guest "export WAYLAND_DISPLAY=wayland-0 XDG_CURRENT_DESKTOP=GNOME XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus; $*"; }
wait_desktop() {
  for i in {1..75}; do
    if gui 'pgrep -u tester -x gnome-shell && gnome-extensions list >/dev/null' 2>/dev/null; then
      sleep 15
      gui 'loginctl list-sessions; gnome-shell --version; cat /etc/debian_version; uname -r; cat /proc/sys/kernel/random/boot_id; df -h /'
      return
    fi
    sleep 4
  done
  return 1
}
key() { mon "sendkey $1 80"; sleep "${2:-1}"; }
password() {
  local pass i
  read -r pass < /tmp/vm-pass
  echo "::add-mask::$pass"
  for (( i=0; i<${#pass}; i++ )); do mon "sendkey ${pass:i:1} 60"; done
  key ret 6
}
locked() { gui 'loginctl show-session "$(loginctl show-user tester -p Display --value)" -p LockedHint --value'; }
failures() {
  guest 'sudo journalctl -b -q --no-pager -g "pam_unix.*gdm-password.*authentication failure" | wc -l'
}
lock() {
  local previous
  previous=$(failures)
  key meta_l-l 5
  [[ $(locked) == yes ]] || { echo "Super+L did not lock"; return 1; }
  key shift 2
  shot "$1-clock"
  key ret 3; shot "$1-password"
  key x 0.3; key ret 3
  shot "$1-rejected"
  sleep 3
  [[ $(locked) == yes ]]
  [[ $(failures) -gt $previous ]] || { echo "Missing authentication failure"; return 1; }
  password
  [[ $(locked) == no ]]
  echo "PASS $1 rejects a wrong password and unlocks"
}
# The greeter runs as Debian-gdm, gdm or gdm-greeter depending on the release.
greeter() {
  guest 'session=$(loginctl show-seat seat0 -p ActiveSession --value)
    test -n "$session" && test "$(loginctl show-session "$session" -p Class --value)" = greeter && pgrep -x gnome-shell'
}
reboot() {
  if [[ ${UBUNTU:-} == 24.04 || ${UBUNTU:-} == 25.10 ]]; then
    # Second boot of these cloud images, without bonpland too: 24.04 can stop before sshd starts, and 25.10 has no network.
    guest 'set -e; sudo systemctl restart gdm3; ls -l /dev/dri'
  else
    gui 'sudo systemctl reboot' || true
    sleep 12
  fi
  for _ in {1..60}; do
    if greeter 2>/dev/null; then break; fi
    sleep 3
  done
  sleep 10
  shot "$1-gdm"
  guest 'loginctl list-sessions; cat /etc/os-release'
  greeter
  key ret 3
  shot "$1-gdm-password"
  password
  wait_desktop | tee "out/$1-boot.log"
  key esc 2
  [[ $(identify -format '%wx%h' "out/$1-gdm.png") == 1920x1080 ]]
}
credentials() {
  ssh-keygen -q -t ed25519 -N '' -f /tmp/vm-key
  (umask 077; openssl rand -hex 10 > /tmp/vm-pass)
  echo "::add-mask::$(cat /tmp/vm-pass)"
  hash=$(openssl passwd -6 -stdin < /tmp/vm-pass)
  echo "::add-mask::$hash"
}
case "$1" in
ubuntu)
  credentials
  image="ubuntu-$UBUNTU-server-cloudimg-amd64.img"
  case $UBUNTU in 24.04) name=noble ;; 25.10) name=questing ;; 26.04) name=resolute ;; *) name=stonking ;; esac
  base="https://cloud-images.ubuntu.com/releases/$name/release"
  curl -fsSL --retry 4 "$base/SHA256SUMS" > /tmp/sums
  curl -fsSL --retry 4 "$base/$image" -o "/tmp/$image"
  (cd /tmp; grep -F " *$image" sums | sha256sum -c -) | tee out/image.log
  qemu-img convert -O raw "/tmp/$image" /tmp/disk.raw
  truncate -s 40G /tmp/disk.raw
  cat >/tmp/seed <<EOF
#cloud-config
users:
  - name: tester
    gecos: Tester
    shell: /bin/bash
    groups: [sudo]
    sudo: ALL=(ALL) NOPASSWD:ALL
    lock_passwd: false
    passwd: '$hash'
    ssh_authorized_keys:
      - $(cat /tmp/vm-key.pub)
ssh_pwauth: false
EOF
  cloud-localds /tmp/seed.img /tmp/seed
  "${vm[@]}" -drive file=/tmp/seed.img,format=raw,if=virtio,readonly=on -serial file:/tmp/boot.log
  for _ in {1..60}; do
    if guest true 2>/dev/null; then break; fi
    sleep 4
  done
  guest 'set -e; cloud-init status --wait; sudo apt-get update -qq
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends gdm3 ubuntu-session gnome-shell gnome-settings-daemon ubuntu-settings yaru-theme-gnome-shell gnome-shell-extension-ubuntu-dock gnome-control-center nautilus gnome-terminal xwayland dbus-user-session libgl1-mesa-dri curl git xdg-user-dirs >/dev/null
    if ! test -c /dev/dri/card0 && ! test -c /dev/dri/card1; then
      sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "linux-modules-extra-$(uname -r)"
      sudo modprobe virtio_gpu
    fi
    sudo systemctl set-default graphical.target; sudo loginctl enable-linger tester; xdg-user-dirs-update'
  tar --exclude=.git --exclude=out -cf - . | guest 'mkdir .repo && tar -C .repo -xf -'
  gui 'cd .repo && BONPLAND_SKIP_CHROME=1 BONPLAND_SOURCE=$PWD bash install.sh' 2>&1 | tee out/setup.log
  reboot installed
  shot desktop-dark
  lock dark
  gui 'gsettings set org.gnome.desktop.interface color-scheme default'
  sleep 6
  shot desktop-light
  key meta_l-a 3; shot control; key esc 2
  lock light
  ;;

install)
  mkdir -p /tmp/dvd
  sudo mount -o loop,ro /tmp/debian.iso /tmp/dvd
  cp /tmp/dvd/install.amd/{vmlinuz,initrd.gz} /tmp/
  chmod u+w /tmp/initrd.gz
  sudo umount /tmp/dvd
  credentials
  sed "s|RANDOM_HASH|$hash|" test/vm.cfg > /tmp/preseed.cfg
  cat >/tmp/vm-init <<'EOF'
set -e
install -d -m700 -o tester -g tester /home/tester/.ssh
install -m600 -o tester -g tester /tmp/vm-key.pub /home/tester/.ssh/authorized_keys
printf '%s\n' 'Defaults:tester verifypw=never' 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/vm-test
chmod 440 /etc/sudoers.d/vm-test
visudo -c
echo 'PasswordAuthentication no' >/etc/ssh/sshd_config.d/01-vm.conf
sed -i '/^\[daemon\]/a AutomaticLoginEnable=true\nAutomaticLogin=tester' /etc/gdm3/daemon.conf
EOF
  (cd /tmp; echo -e 'preseed.cfg\nvm-init\nvm-key.pub' | cpio -o -H newc | gzip >> initrd.gz)
  truncate -s 48G /tmp/disk.raw
  "${vm[@]}" -serial file:/tmp/installer.log -no-reboot -cdrom /tmp/debian.iso \
    -kernel /tmp/vmlinuz -initrd /tmp/initrd.gz -append 'auto=true priority=critical preseed/file=/preseed.cfg locale=en_US.UTF-8 keymap=us DEBIAN_FRONTEND=text console=ttyS0,115200n8 --- quiet'
  pid=$(cat /tmp/vmpid)
  for i in {1..120}; do
    if ! kill -0 "$pid" 2>/dev/null || [[ ! -e /tmp/vmpid ]]; then break; fi
    sleep 10; tail -c 240 /tmp/installer.log | tr '\r' '\n'; du -h /tmp/disk.raw
  done
  tail -c 1400 /tmp/installer.log
  [[ ! -e /tmp/vmpid ]]
  ;;
boot)
  "${vm[@]}" -serial file:/tmp/boot.log
  wait_desktop | tee out/first-boot.log
  gui 'sudo -n -v && sudo -n true'
  gui 'set -e; ls -la /usr/share/gnome-shell/; for f in /usr/share/gnome-shell/*gresource /usr/share/gnome-shell/theme/*gresource; do
    test -f "$f" || continue; path=$(readlink -f "$f"); echo "$f -> $path"; dpkg -S "$path" || true
    gresource list "$path" | grep -E "css$|[lL]ock|[lL]ogin" || true; sha256sum "$path"
  done; update-alternatives --get-selections | grep -E "gdm|gnome-shell" || true; cat /usr/share/gnome-shell/modes/*.json || true' | tee out/resources.log
  gui 'for mime in image/png image/jpeg image/webp image/bmp image/tiff image/gif; do LC_ALL=C.UTF-8 gio mime "$mime" | head -1; done > .viewers; cat .viewers'
  gui 'sudo sed -i "/^AutomaticLogin/d" /etc/gdm3/daemon.conf'
  # Only this disposable VM, only while photos.py drives the pointer. Off at login and during lock checks.
  gui 'd=~/.local/share/gnome-shell/extensions/photos-test@localhost; mkdir -p "$d"; cd "$d"; tar xf -' < <(tar -C test/vm-input -cf - .)
  tar --exclude=.git --exclude=out -cf - . | guest 'mkdir .repo && tar -C .repo -xf -'
  ;;
setup)
  gui 'cd .repo && bash test/vm-cycle.sh before'
  [[ $INSTALL == public ]] || gui 'cd .repo && bash test/vm-cycle.sh fault' | tee out/rollback.log
  gui 'cd .repo && bash test/vm-cycle.sh busy' # the installer has to wait for its turn
  if [[ $INSTALL == public ]]; then
    gui 'set -eo pipefail; unset BONPLAND_SOURCE
      curl -fsSL https://raw.githubusercontent.com/eyverop/bonpland/main/install.sh | bash
      git ls-remote https://github.com/eyverop/bonpland.git refs/heads/main' 2>&1 | tee out/setup.log
  else
    gui 'cd .repo && sha256sum install.sh && BONPLAND_SOURCE=$PWD bash install.sh' 2>&1 | tee out/setup.log
  fi
  if grep -F 'Something above failed' out/setup.log; then exit 1; fi
  grep -F 'Another program is installing' out/setup.log
  ;;
verify)
  gui 'cd .repo && bash test/vm-cycle.sh installed'
  reboot installed
  first=$(grep -E '^[0-9a-f-]{36}$' out/first-boot.log)
  second=$(grep -E '^[0-9a-f-]{36}$' out/installed-boot.log)
  [[ "$first" != "$second" ]]
  rc=0
  gui "cd .repo && bash test/vm-check.sh $INSTALL" 2>&1 | tee out/check.log || rc=1
  shot desktop-dark
  lock dark
  gui 'gsettings set org.gnome.desktop.interface color-scheme default'
  sleep 6; shot desktop-light
  gui 'gsettings get org.gnome.desktop.interface gtk-theme | grep MacTahoe-Light-solid'
  lock light
  for pair in meta_l-x:system meta_l-a:control meta_l-n:calendar ctrl-meta_l-spc:search; do
    key "${pair%:*}" 3; shot "${pair#*:}"; key esc 2
  done
  key meta_l-e 5; shot files
  key meta_l-i 6; shot settings
  gui 'systemd-run --user --collect gnome-terminal'
  sleep 5; shot terminal
  gui 'systemd-run --user --unit=vm-notes /usr/local/share/bonpland-notes/bonpland-notes'
  sleep 12
  gui 'systemctl --user is-active vm-notes || { journalctl --user -u vm-notes -n 30; exit 1; }' || rc=1
  shot notes
  gui 'systemd-run --user --collect google-chrome-stable --no-first-run --no-default-browser-check'
  sleep 12; shot chrome
  # Hold the actual Alt+Tab keys long enough to see the previews in the framebuffer.
  # QEMU waits the whole time after every press and every release: Tab goes down at 6 s, Alt comes up at 18 and other keys wait until 24.
  mon 'sendkey alt-tab 6000'; held=$SECONDS
  appears coverflow chrome 14 || rc=1
  sleep $(( held + 25 > SECONDS ? held + 25 - SECONDS : 0 ))
  appears switch-result coverflow || rc=1
  key meta_l-tab; appears mission switch-result || rc=1
  key esc; appears after-mission mission || rc=1
  key meta_l-d 5
  gui 'gsettings set org.gnome.desktop.background picture-uri "file://$HOME/.local/share/backgrounds/MacTahoe/MacTahoe-day.jpeg"
    gsettings set org.gnome.desktop.background picture-uri-dark "file://$HOME/.local/share/backgrounds/MacTahoe/MacTahoe-night.jpeg"'
  sleep 5; shot glass-wallpaper
  gui 'systemd-run --user --collect gnome-calendar'
  appears glass-calendar glass-wallpaper 40 || rc=1
  gui 'gio launch "$HOME/.local/share/applications/org.gnome.Calculator.desktop" >/dev/null 2>&1' # or ssh waits until it is closed
  sleep 5; shot glass-calculator
  gui 'gsettings --schemadir "$HOME/.local/share/gnome-shell/extensions/bonpland@eyverop/schemas" set org.gnome.shell.extensions.bonpland liquid-glass false'
  sleep 3; shot glass-disabled
  gui 'gsettings --schemadir "$HOME/.local/share/gnome-shell/extensions/bonpland@eyverop/schemas" set org.gnome.shell.extensions.bonpland liquid-glass true
    gsettings set org.gnome.desktop.interface color-scheme prefer-dark
    pkill -x gnome-calendar; pkill -x gnome-calculato; sleep 2
    systemd-run --user --collect gnome-calendar' # before GTK 4.20 an open window keeps the other style
  sleep 6
  gui 'gio launch "$HOME/.local/share/applications/org.gnome.Calculator.desktop" >/dev/null 2>&1'
  sleep 5; shot glass-night
  gui 'pkill -x gnome-calendar; pkill -x gnome-calculato; systemd-run --user --collect nautilus --new-window'
  sleep 6; shot glass-files
  key meta_l-d 2
  gui 'gsettings set org.gnome.desktop.background picture-uri "file://$HOME/.local/share/backgrounds/bonpland/bonpland-light.jpg"
    gsettings set org.gnome.desktop.background picture-uri-dark "file://$HOME/.local/share/backgrounds/bonpland/bonpland-dark.jpg"
    gsettings set org.gnome.desktop.interface color-scheme default'
  sleep 5
  exit "$rc"
  ;;
photos)
  gui 'cd .repo && bash test/photos.sh vm' 2>&1 | tee out/photos.log | while IFS= read -r line; do
    echo "$line"
    if [[ $line =~ ^SCREEN:([[:alnum:]_.-]+)$ ]]; then
      shot "photos-${BASH_REMATCH[1]}"
      guest 'touch /tmp/captured' </dev/null
    fi
  done
  ;;
cycle)
  gui 'gsettings set org.gnome.desktop.interface color-scheme prefer-dark'
  for phase in package update restore; do
    gui "cd .repo && bash test/vm-cycle.sh $phase" 2>&1 | tee "out/$phase.log"
    reboot "$phase"
    lock "$phase"
    if [[ $phase == restore ]]; then
      gui 'cd .repo && bash test/vm-cycle.sh restored'
    else
      gui 'cd .repo && bash test/vm-cycle.sh installed'
      /usr/bin/python3 test/vm-pixels.py "$phase" dark
    fi
  done
  ;;
report)
  [[ ! -e /tmp/boot.log ]] || tail -c 200000 /tmp/boot.log > out/boot.log # why it did not start, when it does not
  [[ ! -S /tmp/monitor ]] || shot last || true
  if [[ -S /tmp/monitor ]]; then
    gui 'df -h /; sudo dpkg --audit
      ps -C gnome-shell -L -o pid,lwp,stat,pcpu,wchan:24,comm
      loginctl list-sessions
      gsettings get org.gnome.desktop.interface color-scheme
      timeout 5 gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.freedesktop.DBus.Peer.Ping || echo "Shell did not answer"
      timeout 5 gnome-extensions list --active || echo "No active extension list"
      journalctl --user -b -n 80 --no-pager _COMM=gnome-shell
      sudo journalctl -k -b --no-pager -g "drm|gpu|hang|oom|stall" | tail -40' >out/session.log 2>&1 || true
    mon quit || true
  fi
  rm -f /tmp/seed /tmp/seed.img /tmp/vm-pass /tmp/vm-key /tmp/preseed.cfg /tmp/initrd.gz
  ;;
esac
