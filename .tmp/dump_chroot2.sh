#!/bin/bash
# 重试：chroot 里要让 /dev/shm 可用（PG 共享内存），用 --rbind 而不是 --bind
set -uo pipefail
MNT=/mnt/snap3
OUT=/mnt/f/vps_snapshot/fintech_db.dump

for d in dev proc sys; do
  umount -f "$MNT/$d" 2>/dev/null || true
  mount --rbind "/$d" "$MNT/$d" 2>/dev/null || mount --bind "/$d" "$MNT/$d" 2>/dev/null || true
done
mountpoint -q "$MNT/dev/shm" || { mount --bind /dev/shm "$MNT/dev/shm" 2>/dev/null || true; }
ls -ld "$MNT/dev/shm" 2>/dev/null
df -h "$MNT/dev/shm" 2>/dev/null | tail -1

echo "== chroot 启动 PG15 =="
chroot "$MNT" /bin/bash -c '
PGBIN=/usr/lib/postgresql/15/bin
mkdir -p /var/run/postgresql /tmp
chown postgres:postgres /var/run/postgresql
rm -f /var/lib/postgresql/15/main/postmaster.pid 2>/dev/null
su postgres -c "$PGBIN/pg_ctl -D /var/lib/postgresql/15/main -o \"-c config_file=/etc/postgresql/15/main/postgresql.conf\" -l /tmp/pg_start.log -w -t 120 start"
if [ $? -ne 0 ]; then echo START_FAIL; tail -40 /tmp/pg_start.log; exit 1; fi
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
for d in dev/shm dev proc sys; do umount -f "$MNT/$d" 2>/dev/null || true; done
echo "== 完 =="
