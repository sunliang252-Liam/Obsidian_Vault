#!/bin/bash
# 在快照镜像内部（chroot）启动 PostgreSQL 15，把 fintech_db dump 出来
set -uo pipefail
IMG=/mnt/f/vps_snapshot/extract/vm-2100058.disk
MNT=/mnt/snapshot
OUT=/mnt/f/vps_snapshot/fintech_db.dump

umount "$MNT" 2>/dev/null
LOOP=$(losetup -j "$IMG" | cut -d: -f1 | head -1)
[ -z "$LOOP" ] && LOOP=$(losetup -fP --show "$IMG")
echo "loop=$LOOP"

echo "== 以读写方式挂根分区 =="
mount -o rw "${LOOP}p3" "$MNT" || { echo "挂载失败"; exit 1; }

echo "== 绑定 /dev /proc /sys =="
for d in dev proc sys; do
  mount --bind "/$d" "$MNT/$d" 2>/dev/null || echo "  bind /$d 失败（可能已挂）"
done

echo "== chroot 内启动 PG15 =="
chroot "$MNT" /bin/bash -c '
set -x
mkdir -p /var/run/postgresql /tmp
chown postgres:postgres /var/run/postgresql
PGBIN=/usr/lib/postgresql/15/bin
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -o \"-c config_file=/etc/postgresql/15/main/postgresql.conf\" -l /tmp/pg_start.log -w -t 60 start" || { tail -30 /tmp/pg_start.log; exit 1; }
echo "== 库内表数 =="
su postgres -c "$PGBIN/psql -d fintech_db -tAc \"select count(*) from information_schema.tables where table_schema='public'\""
echo "== 开始 dump =="
su postgres -c "$PGBIN/pg_dump -Fc -d fintech_db -f /tmp/fintech_db.dump" && echo DUMP_OK || echo DUMP_FAIL
ls -lh /tmp/fintech_db.dump 2>/dev/null
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -m fast stop" || true
'

echo "== 取出 dump =="
if [ -f "$MNT/tmp/fintech_db.dump" ]; then
  cp "$MNT/tmp/fintech_db.dump" "$OUT"
  ls -lh "$OUT"
  md5sum "$OUT"
else
  echo "!! dump 文件不存在"
fi

echo "== 清理 =="
for d in dev proc sys; do umount "$MNT/$d" 2>/dev/null; done
sync
umount "$MNT" 2>/dev/null
losetup -d "$LOOP" 2>/dev/null
echo "== 完 =="
