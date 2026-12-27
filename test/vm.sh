#!/bin/bash
set -euo pipefail
vm=(qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 6G -display none -vga virtio
  -drive file=/tmp/disk.raw,format=raw,if=virtio,cache=unsafe,discard=unmap
  -nic user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:2222-:22
  -monitor unix:/tmp/monitor,server=on,wait=off -daemonize -pidfile /tmp/vmpid)
mon() { echo "$*" | socat -t 0.35 - UNIX-CONNECT:/tmp/monitor >/dev/null; }
shot() { mon "screendump /tmp/$1.ppm"; sleep 1; convert "/tmp/$1.ppm" "out/$1.png"; }
opts=(-i /tmp/vm-key -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/tmp/vm-host -o ConnectTimeout=5 -o BatchMode=yes)
guest() { ssh -p 2222 "${opts[@]}" tester@127.0.0.1 "$@"; }
gui() { guest "export XDG_CURRENT_DESKTOP=GNOME XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus; $*"; }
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
case "$1" in
install)
  ssh-keygen -q -t ed25519 -N '' -f /tmp/vm-key
  mkdir -p /tmp/dvd
  sudo mount -o loop,ro /tmp/debian.iso /tmp/dvd
  cp /tmp/dvd/install.amd/{vmlinuz,initrd.gz} /tmp/
  chmod u+w /tmp/initrd.gz
  sudo umount /tmp/dvd
  hash=$(openssl rand -hex 24 | openssl passwd -6 -stdin)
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
  shot before
  mon 'sendkey ret'; sleep 2; mon 'sendkey esc'
  gui 'sudo -n -v && sudo -n true'
  gui 'apt-get indextargets --format "\$(CODENAME) \$(COMPONENT) \$(ORIGIN) \$(URI)" "Created-By: Packages"; apt-get indextargets --no-release-info --format "\$(URI)" "Created-By: Packages"' >out/targets.log
  gui 'gsettings get org.gnome.desktop.interface gtk-theme; cat /etc/apt/sources.list*/*.sources /etc/apt/sources.list 2>/dev/null || true'
  scp -P 2222 "${opts[@]}" install.sh debian-gnome.py test/vm-check.sh tester@127.0.0.1:
  ;;
setup)
  for try in 1 2; do
    if gui 'sha256sum install.sh debian-gnome.py; /usr/bin/python3 -u debian-gnome.py' 2>&1 | tee -a out/setup.log; then exit 0; fi
    tail -30 out/setup.log
    sleep 5
  done
  exit 1
  ;;
verify)
  gui 'sudo systemctl reboot' || true
  sleep 15
  wait_desktop | tee out/reboot.log
  first=$(grep -E '^[0-9a-f-]{36}$' out/first-boot.log)
  second=$(grep -E '^[0-9a-f-]{36}$' out/reboot.log)
  [[ "$first" != "$second" ]]
  mon 'sendkey esc'; sleep 2
  shot desktop
  mon 'sendkey ctrl-alt-t'; sleep 6
  shot terminal
  mon 'sendkey ctrl-meta_l-spc' || true
  sleep 3; shot search; mon 'sendkey esc'; sleep 2
  gui 'gapplication launch org.gnome.Nautilus' || true
  sleep 4; shot files
  rc=0
  gui 'bash vm-check.sh' 2>&1 | tee out/check.log || rc=1
  gui 'gsettings set org.gnome.desktop.interface color-scheme prefer-light'
  sleep 6; shot light
  gui 'gsettings get org.gnome.desktop.interface gtk-theme | grep -i MacTahoe-Light'
  gui 'gsettings set org.gnome.desktop.interface color-scheme prefer-dark'
  sleep 6; shot dark
  gui 'gsettings get org.gnome.desktop.interface gtk-theme | grep -i MacTahoe-Dark'
  gui 'cat /etc/apt/sources.list.d/bonpland-trixie.sources; sudo apt-get update; sudo dpkg --audit' 2>&1 | tee out/apt.log
  if grep -Ei 'configured multiple times|^E: |^W: ' out/apt.log out/setup.log; then rc=1; fi
  gui 'mkdir -p ~/vm-page; echo "<!doctype html><meta charset=utf-8><title>Bonpland</title><style>body{background:#0c1d42;color:#f6f8ff;font:24px system-ui;margin:12%}h1{font-size:64px;margin:0}p{color:#afccff}</style><h1>Bonpland</h1><p>Prueba local en Debian 13 · Brave</p>" > ~/vm-page/index.html; systemd-run --user --collect --unit=vm-page python3 -m http.server --bind 127.0.0.1 --directory ~/vm-page 8080'
  gui 'systemd-run --user --collect --unit=smoke-brave flatpak run com.brave.Browser --no-first-run http://127.0.0.1:8080/'
  sleep 15; shot brave-initial
  mon 'sendkey esc'; sleep 5; mon 'sendkey esc'; sleep 5; shot brave
  gui 'flatpak ps --columns=application | grep -F com.brave.Browser; journalctl --user -b --no-pager -u vm-page' | tee -a out/apps.log
  grep -F 'GET / HTTP/1.1" 200' out/apps.log || rc=1
  mon 'sendkey ctrl-shift-w'; sleep 3
  for app in org.onlyoffice.desktopeditors org.dupot.easyflatpak; do
    gui "systemd-run --user --collect --unit=smoke-$app flatpak run $app"
    sleep 15
    shot "$app"
    gui "flatpak ps --columns=application | grep -F '$app'" >>out/apps.log || rc=1
    mon 'sendkey esc'; sleep 1; mon 'sendkey alt-f4'; sleep 3
  done
  gui 'ffmpeg -loglevel error -f lavfi -i testsrc2=size=640x360:rate=24 -t 22 -c:v libx264 -preset ultrafast -y /tmp/test.mp4; ffprobe -v error -show_format /tmp/test.mp4' | tee -a out/apps.log
  gui 'systemd-run --user --collect --unit=smoke-vlc vlc --no-qt-privacy-ask --no-metadata-network-access --play-and-exit /tmp/test.mp4'
  sleep 8; shot vlc
  gui 'pgrep -a -x vlc && gdbus call --session --dest org.mpris.MediaPlayer2.vlc --object-path /org/mpris/MediaPlayer2 --method org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2.Player PlaybackStatus' | tee -a out/apps.log || true
  sleep 6; shot vlc-playing
  sleep 14
  gui 'if pgrep -x vlc; then exit 1; fi' || rc=1
  for app in thunderbird; do
    gui "systemd-run --user --collect --unit=smoke-$app $app"
    sleep 10
    shot "$app"
    gui "pgrep -a -x $app" >>out/apps.log || rc=1
    mon 'sendkey alt-f4'; sleep 3
  done
  gui 'journalctl --user -b --no-pager _COMM=gnome-shell | grep -Ei "JS ERROR|error in extension" || true; gnome-extensions list --active; pgrep -u tester -x gnome-shell' | tee out/shell.log
  gui 'gnome-extensions list --active | grep -Fx dash2dock-lite@icedman.github.com; test "$(gnome-extensions list --active | wc -l)" -ge 9' || rc=1
  gui 'journalctl --user -b --no-pager -u "smoke-*" -n 100' >>out/apps.log
  exit "$rc"
  ;;
report)
  df -h /
  if [[ -f /tmp/installer.log ]]; then tail -c 30000 /tmp/installer.log | tr '\r' '\n' >out/installer.log; fi
  if [[ -S /tmp/monitor ]]; then
    shot final || true
    gui 'df -h /; sudo dpkg --audit; flatpak list --app; gnome-extensions list --enabled --details; journalctl --user -b --no-pager -n 150' >out/session.log 2>&1 || true
    mon quit || true
  fi
  ;;
esac
