#!/bin/bash
# aliyun_bootstrap.sh — 在阿里云 ECS（Ubuntu 22.04/24.04）上初始化港股数据节点 + 只读 SQL 服务
#
# 背景：原 VPS（67.216.201.237，海外）对家宽线路频繁被墙，SSH / 取数都断。
#       迁到国内阿里云后：本机 ↔ 阿里云 直连稳定；阿里云 ↔ 旧 VPS 由服务器出口访问。
#
# 数据来源：全部由本库本地 staging 提供（不依赖旧机也能建起来）：
#       hk_financials_all.csv    2,497 只 / 最新 FY / 四因子原料
#       hk_daily_all.csv         921,537 行 / 2,497 只（370 根，99 只 738 根）
#       hk_weekly_all.csv        804,515 行 / 2,497 只（370 根 ≈ 7 年）
#       hk_industry_plates.csv   113 个富途板块
#       hk_industry_members.csv  2,497 只 板块映射
#       hk_quote_snapshot.csv    2,497 只 最新行情快照
#
# 用法：
#   1) 上传:  scp -r hk_bundle root@<aliyun-ip>:/tmp/
#   2) 执行:  sudo bash /tmp/hk_bundle/aliyun_bootstrap.sh
#      可选:  --pull-old 67.216.201.237   顺带从旧 VPS 拉 A 股全库 fintech_db + 代码
#
# 产出：
#   PostgreSQL  DB=fintech_db            6 张港股表（+ 可选 A 股全库）
#   只读 MCP    http://<ip>:18080/mcp     Bearer Token（脚本末尾打印）
#   systemd     ro-sql.service           开机自启、崩溃自拉
set -euo pipefail

BUNDLE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PULL_OLD=""
while [ $# -gt 0 ]; do
  case "$1" in
    --pull-old) PULL_OLD="$2"; shift 2 ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

DB=fintech_db
log() { echo -e "\n=== $* ==="; }

log "1/7 系统依赖"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq postgresql postgresql-contrib python3 rsync ufw curl >/dev/null
systemctl enable --now postgresql

log "1.5/7 小内存机型调优（2G 内存也能跑）"
MEM_MB=$(awk '/MemTotal/{printf "%d", $2/1024}' /proc/meminfo)
echo "  内存: ${MEM_MB} MB"
if [ "$MEM_MB" -lt 3500 ] && [ ! -f /swapfile ]; then
  # 2G 机型加 2G swap，避免 pg_restore / 大批量 COPY 时 OOM
  fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  echo "  已启用 2G swap"
fi
PGCONF="/etc/postgresql/$(ls /usr/lib/postgresql | sort -V | tail -1)/main/postgresql.conf"
if [ -f "$PGCONF" ]; then
  if [ "$MEM_MB" -lt 3500 ]; then
    sed -i "s/^#\?shared_buffers.*/shared_buffers = 256MB/" "$PGCONF"
    sed -i "s/^#\?work_mem.*/work_mem = 8MB/" "$PGCONF"
    sed -i "s/^#\?maintenance_work_mem.*/maintenance_work_mem = 64MB/" "$PGCONF"
    sed -i "s/^#\?effective_cache_size.*/effective_cache_size = 768MB/" "$PGCONF"
    sed -i "s/^#\?max_connections.*/max_connections = 30/" "$PGCONF"
  fi
  # 只读服务从本机连，放开 127.0.0.1 的 md5（ro_sql_server 走 sudo -u postgres，其实用 peer 就够）
  systemctl restart postgresql
  echo "  PostgreSQL 已按 ${MEM_MB}MB 内存调参并重启"
fi

log "2/7 建库 + 只读角色"
sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='reader') THEN
    CREATE ROLE reader LOGIN PASSWORD 'reader_only_change_me';
  END IF;
END $$;
SQL
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='fintech_db'" | grep -q 1 \
  || sudo -u postgres createdb "$DB"

log "3/7 港股表结构"
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS hk_industry_plates (
    plate_code text PRIMARY KEY, plate_name text NOT NULL, stock_count int,
    updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_industry_members (
    stock_code text PRIMARY KEY, stock_name text, plate_code text, plate_name text,
    updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_quote_snapshot (
    stock_code text PRIMARY KEY, stock_name text, price numeric, pe numeric, pb numeric,
    dividend_yield numeric, market_cap numeric, high_52w numeric, low_52w numeric,
    beta numeric, data_date date, updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_financials_futu (
    code text PRIMARY KEY, name text, fy int, period text, currency text, standards text,
    revenue numeric, net_profit numeric, operating_profit numeric, equity numeric,
    ocf numeric, capex numeric, fcf numeric, da numeric, ebitda numeric,
    updated_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS hk_daily_futu (
    code text NOT NULL, trade_date date NOT NULL,
    open numeric, high numeric, low numeric, close numeric,
    volume numeric, turnover numeric, pe_ratio numeric,
    PRIMARY KEY (code, trade_date));
CREATE TABLE IF NOT EXISTS hk_weekly_futu (
    code text NOT NULL, trade_date date NOT NULL,
    open numeric, high numeric, low numeric, close numeric,
    volume numeric, turnover numeric, pe_ratio numeric,
    PRIMARY KEY (code, trade_date));
SQL

log "4/7 导入 6 份 CSV"
import_csv() {  # $1=文件 $2=表名 $3=列
  local f="$1" t="$2" cols="$3"
  if [ ! -f "$BUNDLE/$f" ]; then echo "  跳过（缺$f）"; return; fi
  sudo -u postgres psql -d "$DB" -q -v ON_ERROR_STOP=1 \
    -c "\copy $t ($cols) FROM '$BUNDLE/$f' WITH (FORMAT csv, HEADER true, NULL '')"
  local n; n=$(sudo -u postgres psql -d "$DB" -tAc "select count(*) from $t")
  echo "  $t ← $f : $n 行"
}
sudo -u postgres psql -d "$DB" -q -c "TRUNCATE hk_financials_futu, hk_daily_futu, hk_weekly_futu, hk_industry_plates, hk_industry_members, hk_quote_snapshot"
import_csv hk_industry_plates.csv  hk_industry_plates  "plate_code,plate_name,stock_count"
import_csv hk_industry_members.csv hk_industry_members "stock_code,stock_name,plate_code,plate_name"
import_csv hk_quote_snapshot.csv   hk_quote_snapshot   "stock_code,stock_name,price,pe,pb,dividend_yield,market_cap,high_52w,low_52w,beta,data_date"
import_csv hk_financials_all.csv   hk_financials_futu  "code,name,fy,period,currency,standards,revenue,net_profit,operating_profit,equity,ocf,capex,fcf,da,ebitda"
import_csv hk_daily_all.csv        hk_daily_futu       "code,trade_date,open,high,low,close,volume,turnover,pe_ratio"
import_csv hk_weekly_all.csv       hk_weekly_futu      "code,trade_date,open,high,low,close,volume,turnover,pe_ratio"

log "5/7 从旧 VPS 拉 A 股全库（可选）"
if [ -n "$PULL_OLD" ]; then
  install -d /tmp/oldvps
  rsync -az -e "ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15" \
        "root@${PULL_OLD}:/opt/fintech/" /tmp/oldvps/ || echo "  !! rsync /opt/fintech 失败"
  ssh -o StrictHostKeyChecking=no -o ConnectTimeout=15 "root@${PULL_OLD}" \
      "sudo -u postgres pg_dump -Fc $DB" > /tmp/oldvps/fintech_db.dump || echo "  !! pg_dump 失败"
  if [ -s /tmp/oldvps/fintech_db.dump ]; then
    systemctl stop postgresql
    sudo -u postgres dropdb --if-exists "$DB"
    sudo -u postgres createdb "$DB"
    sudo -u postgres pg_restore -d "$DB" --no-owner --no-privileges --clean --if-exists \
        /tmp/oldvps/fintech_db.dump || echo "  !! 恢复有告警（通常可忽略）"
    systemctl start postgresql
    echo "  旧库恢复完成：$(sudo -u postgres psql -d $DB -tAc "select count(*) from information_schema.tables where table_schema='public'") 张表"
  fi
fi

log "6/7 只读 SQL MCP 服务"
install -d /opt/fintech /etc/ro-sql /var/log/ro-sql
install -m 755 "$BUNDLE/ro_sql_server.py" /opt/fintech/ro_sql_server.py
CFG=/etc/ro-sql/config.json
[ -f "$CFG" ] || echo '{"db":"fintech_db","host":"0.0.0.0","port":18080,"max_rows":1000,"statement_timeout_ms":15000,"per_min":30,"per_day":2000,"pg_role":"reader","run_as_user":"postgres","audit_log":"/var/log/ro-sql/audit.jsonl","tokens":{}}' > "$CFG"
chmod 640 "$CFG"
cat > /etc/systemd/system/ro-sql.service <<'UNIT'
[Unit]
Description=Read-only SQL MCP for fintech_db
After=network.target postgresql.service
Requires=postgresql.service

[Service]
Type=simple
User=root
ExecStart=/usr/bin/python3 /opt/fintech/ro_sql_server.py serve --config /etc/ro-sql/config.json --host 0.0.0.0 --port 18080
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT
# 授权：reader 只读
sudo -u postgres psql -d "$DB" -q -c "GRANT SELECT ON ALL TABLES IN SCHEMA public TO reader; ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO reader;"
systemctl daemon-reload
systemctl enable --now ro-sql.service

log "7/7 防火墙 + 校验"
ufw allow 22/tcp >/dev/null 2>&1 || true
ufw allow 18080/tcp >/dev/null 2>&1 || true
sleep 1
curl -s -o /dev/null -w "  本机 18080 -> HTTP %{http_code}（405=服务在，正常）\n" --max-time 5 http://127.0.0.1:18080/health || true

TOKEN=$(python3 /opt/fintech/ro_sql_server.py token add --person dsh-ingest --config "$CFG" | awk '/^token/{print $3}')
IP=$(curl -s --max-time 5 https://api.ipify.org || hostname -I | awk '{print $1}')

cat <<EOF

================ 迁移完成 ================
数据库   : $DB
港股表   : $(sudo -u postgres psql -d "$DB" -tAc "select string_agg(table_name,', ') from information_schema.tables where table_schema='public' and table_name like 'hk_%'")
只读服务 : http://${IP}:18080/mcp
令牌     : ${TOKEN}
审计日志 : /var/log/ro-sql/audit.jsonl

在本机更新（两处）：
  1) ~/.dsh/config/ro_sql.json   {"base":"http://${IP}:18080/mcp","token":"${TOKEN}","person":"dsh-ingest"}
  2) tools/vps_tunnel.py         DEFAULT_TARGET = "${IP}"   # 国内直连，隧道可不用了
验证：python tools/vps_query.py tables
==========================================
EOF
