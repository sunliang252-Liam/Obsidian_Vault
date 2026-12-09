#!/bin/bash
# 在已挂载的 /mnt/snap3（rw）里 chroot 启动 PG15 并 dump fintech_db
set -uo pipefail
MNT=/mnt/snap3
OUT=/mnt/f/vps_snapshot/fintech_db.dump

for d in dev proc sys; do
  mountpoint -q "$MNT/$d" || mount --bind "/$d" "$MNT/$d" 2>/dev/null || true
done

echo "== chroot 内启动 PG15 =="
chroot "$MNT" /bin/bash -c '
PGBIN=/usr/lib/postgresql/15/bin
mkdir -p /var/run/postgresql /tmp
chown postgres:postgres /var/run/postgresql
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -o \"-c config_file=/etc/postgresql/15/main/postgresql.conf\" -l /tmp/pg_start.log -w -t 120 start"
if [ $? -ne 0 ]; then echo "START_FAIL"; tail -40 /tmp/pg_start.log; exit 1; fi
echo START_OK
su postgres -c "$PGBIN/psql -d fintech_db -tAc \"select count(*) from information_schema.tables where table_schema='\''public'\''\""
echo "== pg_dump =="
su postgres -c "$PGBIN/pg_dump -Fc -d fintech_db -f /tmp/fintech_db.dump"
echo "dump_rc=$?"
ls -lh /tmp/fintech_db.dump
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -m fast stop" || true
' 2>&1

echo "== 取出文件 =="
if [ -f "$MNT/tmp/fintech_db.dump" ]; then
  cp "$MNT/tmp/fintech_db.dump" "$OUT"
  ls -lh "$OUT"; md5sum "$OUT"
else
  echo "!! 没找到 dump"
fi

echo "== 卸载 bind（保留 /mnt/snap3 稍后处理）=="
for d in dev proc sys; do umount -f "$MNT/$d" 2>/dev/null || true; done
echo "== 完 =="
