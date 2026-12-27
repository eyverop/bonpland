#!/usr/bin/env bash
# The copy of the system: a small Ubuntu on a disk of its own, copied by the function of install.sh, damaged and restored. Runs as root outside a container.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")" && pwd) version=$1 root=/mnt/copy
if [[ $version != inside ]]; then
  docker run --name copy "ubuntu:$version" bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends sudo cron timeshift udev >/dev/null'
  truncate -s 9G /mnt/copy.img
  echo 'type=83' | sfdisk -q /mnt/copy.img
  # In a volume, as when Ubuntu encrypts the disk. Timeshift ignores what is right on a loop device.
  command -v pvcreate >/dev/null || apt-get install -y -qq lvm2 >/dev/null
  disk=$(losetup -fP --show /mnt/copy.img); udevadm settle; vgcreate -q copy "${disk}p1"; lvcreate -q -l 100%FREE -n root copy; mkfs.ext4 -q /dev/copy/root; udevadm settle
  mkdir -p "$root"; mount /dev/copy/root "$root"
  docker export copy | tar -x -C "$root"; ln -sf ../proc/self/mounts "$root/etc/mtab"
  echo "UUID=$(blkid -s UUID -o value /dev/copy/root) / ext4 defaults 0 1" > "$root/etc/fstab" # Timeshift reads there where to restore
  echo "127.0.0.1 localhost $(hostname)" > "$root/etc/hosts"
  sed '$d' "$here/../install.sh" > "$root/parts.sh"; cp "$0" "$root/copy.sh"
  for dir in dev sys run/udev; do mkdir -p "$root/$dir"; mount --bind "/$dir" "$root/$dir"; done
  # Going back ends in a restart, and here it would be the one of the whole machine.
  for name in reboot shutdown; do rm -f "$root/usr/sbin/$name"; printf '#!/bin/sh\necho "RESTART $*"\n' > "$root/usr/sbin/$name"; chmod +x "$root/usr/sbin/$name"; done
  exec unshare --pid --fork --mount-proc="$root/proc" chroot "$root" bash /copy.sh inside
fi

fail() { echo "FAIL: $*" >&2; cat /tmp/work/log 2>/dev/null || true; exit 1; }
source /parts.sh
say() { echo "$*"; }; warn() { echo "$*"; }; failure() { warn "$@"; failed=1; }
work=/tmp/work failed='' HOME=/home/tester; mkdir -p "$work" "$HOME"; echo mine > "$HOME/file"
fallocate -l 4G /filler
[[ $(copy_system) == *"No copy of the system: it needs"* && ! -d /timeshift ]] || fail "it copies without room"
rm /filler
SECONDS=0; copy_system; echo "copied in ${SECONDS}s"
[[ -z $failed ]] || { lsblk -f; cat /proc/self/mounts; fail "no copy"; }
! grep "not mounted" /tmp/work/log || echo "it needed a second try"
timeshift --list --scripted
name=$(ls /timeshift/snapshots)
[[ -e /timeshift/snapshots/$name/localhost/usr/bin/sudo ]] || fail "the copy is empty"
[[ ! -e /timeshift/snapshots/$name/localhost/home/tester/file ]] || fail "the files of the user are in the copy"
[[ ! -e /etc/cron.d/timeshift-hourly ]] || fail "Timeshift makes copies on its own from now on"
rm /usr/bin/sudo; echo new > /usr/share/new; echo changed > "$HOME/file"
timeshift --restore --scripted --yes --verbose --skip-grub --snapshot "$name" </dev/null > /tmp/restore.log 2>&1 || echo "restore: code $?"
[[ -x /usr/bin/sudo && ! -e /usr/share/new ]] || { tail -40 /tmp/restore.log; tail -20 /var/log/timeshift/*restore*; fail "the system did not go back"; }
[[ $(<"$HOME/file") == changed ]] || fail "going back touched the files of the user"
echo "OK the system goes back"
