#!/bin/bash
# 挂载快照磁盘镜像并做体检
set -uo pipefail
IMG=/mnt/f/vps_snapshot/extract/vm-2100058.disk
MNT=/mnt/snapshot

echo "== file 类型 =="
file "$IMG"

echo "== 分区表 =="
parted -s "$IMG" unit s print 2>/dev/null || fdisk -l "$IMG" 2>/dev/null | head -20

echo "== 挂 loop =="
LOOP=$(losetup -fP --show "$IMG")
echo "loop=$LOOP (rc=$?)"
lsblk "$LOOP" 2>/dev/null

echo "== 尝试挂载各分区 =="
mkdir -p "$MNT"
mounted=""
for part in "${LOOP}p1" "${LOOP}p2" "${LOOP}p3" "$LOOP"; do
  [ -b "$part" ] || continue
  echo "-- 试 $part ($(blkid -o value -s TYPE "$part" 2>/dev/null))"
  if mount -o ro "$part" "$MNT" 2>/dev/null; then
    mounted="$part"
    echo "   挂载成功: $part -> $MNT"
    break
  fi
done
if [ -z "$mounted" ]; then echo "!! 没有任何分区挂载成功"; exit 1; fi

echo "== 系统识别 =="
grep -E "^(PRETTY_NAME|VERSION_ID)" "$MNT/etc/os-release" 2>/dev/null

echo "== PostgreSQL 版本目录 =="
ls "$MNT/usr/lib/postgresql" 2>/dev/null

echo "== 数据目录 =="
du -sh "$MNT"/var/lib/postgresql/*/main 2>/dev/null
cat "$MNT"/var/lib/postgresql/*/main/PG_VERSION 2>/dev/null

echo "== 库长什么样 =="
ls "$MNT"/var/lib/postgresql/*/main/base 2>/dev/null | head -5

echo "== /opt/fintech =="
ls "$MNT/opt/fintech" 2>/dev/null
ls "$MNT/etc/systemd/system/"*.service 2>/dev/null
