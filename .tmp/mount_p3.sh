#!/bin/bash
set -uo pipefail
IMG=/mnt/f/vps_snapshot/extract/vm-2100058.disk
MNT=/mnt/snapshot
umount "$MNT" 2>/dev/null
LOOP=$(losetup -j "$IMG" | cut -d: -f1 | head -1)
[ -z "$LOOP" ] && LOOP=$(losetup -fP --show "$IMG")
echo "loop=$LOOP"
echo "== 分区类型 =="
for p in "${LOOP}p1" "${LOOP}p2" "${LOOP}p3"; do
  [ -b "$p" ] && echo "$p -> $(blkid -o value -s TYPE $p 2>/dev/null)"
done
echo "== 挂 p3（根分区）=="
mount -o ro "${LOOP}p3" "$MNT" && echo "挂载成功" || { echo "p3 挂载失败，试 lvm"; vgscan 2>/dev/null; vgchange -ay 2>/dev/null; ls /dev/mapper 2>/dev/null; }
echo "== 系统 =="
grep -E "^(PRETTY_NAME|VERSION_ID)" "$MNT/etc/os-release" 2>/dev/null
echo "== PG 版本 =="
ls "$MNT/usr/lib/postgresql" 2>/dev/null
echo "== 数据目录 =="
du -sh "$MNT"/var/lib/postgresql/*/main 2>/dev/null
echo -n "PG_VERSION: "; cat "$MNT"/var/lib/postgresql/*/main/PG_VERSION 2>/dev/null
echo "== fintech 相关 =="
ls "$MNT/opt/fintech" 2>/dev/null | head
ls "$MNT/etc/systemd/system/" 2>/dev/null | head -10
echo "== 空间 =="
df -h /mnt/f | tail -1
