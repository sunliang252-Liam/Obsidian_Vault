#!/bin/bash
# 把从快照里 dump 出来的旧 fintech_db 恢复进本机 PostgreSQL 16
set -uo pipefail
DUMP=/mnt/f/vps_snapshot/fintech_db.dump
DB=fintech_db

echo "== 本机 PG 状态 =="
systemctl is-active postgresql || pg_ctlcluster 16 main start || true
sudo -u postgres psql -tAc "select version()" | head -1

echo "== 确保 reader 角色存在 =="
sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='reader') THEN
    CREATE ROLE reader LOGIN PASSWORD 'reader_local_change_me';
  END IF;
END $$;
SQL

echo "== 恢复前表数 =="
sudo -u postgres psql -d "$DB" -tAc "select count(*) from information_schema.tables where table_schema='public'"

echo "== pg_restore（--clean --if-exists --no-owner --no-privileges）=="
time sudo -u postgres pg_restore -d "$DB" --clean --if-exists --no-owner --no-privileges \
  --verbose "$DUMP" 2>&1 | tail -25

echo "== 恢复后校验 =="
sudo -u postgres psql -d "$DB" -tAc "select count(*) as tables from information_schema.tables where table_schema='public'"
sudo -u postgres psql -d "$DB" -c "
select relname as table_name, n_live_tup as rows
from pg_stat_user_tables
order by n_live_tup desc limit 15;"
