#!/bin/bash
# 从 carve 出来的根分区镜像里 dump fintech_db（chroot 启动镜像自带的 PostgreSQL 15）
set -uo pipefail
P3=/mnt/f/vps_snapshot/extract/p3.img
MNT=/mnt/snap3
OUT=/mnt/f/vps_snapshot/fintech_db.dump

mkdir -p "$MNT"
mountpoint -q "$MNT" && umount -f "$MNT"
echo "== 挂载 p3.img =="
mount -t ext4 -o loop,rw "$P3" "$MNT" || { echo "挂载失败"; exit 1; }
ls "$MNT" | head -5
grep -E "^(PRETTY_NAME|VERSION_ID)" "$MNT/etc/os-release" 2>/dev/null

echo "== 绑定 /dev /proc /sys =="
for d in dev proc sys; do mount --bind "/$d" "$MNT/$d" 2>/dev/null || true; done

echo "== chroot 启动 PG15 并 dump =="
chroot "$MNT" /bin/bash -c '
set -x
PGBIN=/usr/lib/postgresql/15/bin
mkdir -p /var/run/postgresql /tmp
chown postgres:postgres /var/run/postgresql
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -o \"-c config_file=/etc/postgresql/15/main/postgresql.conf\" -l /tmp/pg_start.log -w -t 90 start" || { echo "启动失败"; tail -40 /tmp/pg_start.log; exit 1; }
echo "== 表数 =="
su postgres -c "$PGBIN/psql -d fintech_db -tAc \"select count(*) from information_schema.tables where table_schema=CURRENT_SCHEMA\""
echo "== dump =="
su postgres -c "$PGBIN/pg_dump -Fc -d fintech_db -f /tmp/fintech_db.dump" && echo DUMP_OK || echo DUMP_FAIL
ls -lh /tmp/fintech_db.dump
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -m fast stop" || true
'

echo "== 取出 dump =="
if [ -f "$MNT/tmp/fintech_db.dump" ]; then
  cp "$MNT/tmp/fintech_db.dump" "$OUT"
  ls -lh "$OUT"; md5sum "$OUT"
else
  echo "!! dump 不存在"
fi

echo "== 清理 =="
for d in dev proc sys; do umount -f "$MNT/$d" 2>/dev/null; done
sync
umount -f "$MNT" 2>/dev/null
echo "== 完 =="
