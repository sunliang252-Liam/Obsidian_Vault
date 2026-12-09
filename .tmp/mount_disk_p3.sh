#!/bin/bash
set -uo pipefail
IMG=/mnt/f/vps_snapshot/extract/vm-2100058.disk
P3=/mnt/f/vps_snapshot/extract/p3.img
MNT=/mnt/snap3

losetup -D 2>/dev/null
sleep 1
echo "== 挂整盘镜像的 p3 =="
L=$(losetup -fP --show "$IMG")
echo "loop=$L"
lsblk "$L" | head -6
mkdir -p "$MNT"
if mount -t ext4 -o rw "${L}p3" "$MNT"; then
  echo "MOUNT_OK(rw on disk p3)"
else
  echo "rw 失败，试 ro"
  if mount -t ext4 -o ro "${L}p3" "$MNT"; then echo "MOUNT_OK(ro)"; else echo "MOUNT_FAIL"; fi
fi
ls "$MNT" 2>/dev/null | head -5
grep -E "^PRETTY_NAME" "$MNT/etc/os-release" 2>/dev/null
