#!/bin/bash
# import_hk_to_vps.sh — 在 VPS 上把港股 CSV 灌进 PostgreSQL（幂等：先 TRUNCATE 再 COPY）
# 用法（在 VPS 上执行，CSV 已 scp 到 /tmp/hk/）:
#     sudo bash /tmp/hk/import_hk_to_vps.sh
set -euo pipefail

DIR=/tmp/hk
DB=fintech_db

echo "== 文件 =="
ls -lh "$DIR"/*.csv

echo "== 1. 财报 hk_financials_futu =="
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
BEGIN;
TRUNCATE hk_financials_futu;
\copy hk_financials_futu (code,name,fy,period,currency,standards,revenue,net_profit,operating_profit,equity,ocf,capex,fcf,da,ebitda) FROM '/tmp/hk/hk_financials_all.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
SQL

echo "== 2. 日K hk_daily_futu =="
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
BEGIN;
TRUNCATE hk_daily_futu;
\copy hk_daily_futu (code,trade_date,open,high,low,close,volume,turnover,pe_ratio) FROM '/tmp/hk/hk_daily_all.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
SQL

echo "== 3. 周K hk_weekly_futu（新建） =="
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS hk_weekly_futu (
    code        text        NOT NULL,
    trade_date  date        NOT NULL,
    open        numeric,
    high        numeric,
    low         numeric,
    close       numeric,
    volume      numeric,
    turnover    numeric,
    pe_ratio    numeric,
    PRIMARY KEY (code, trade_date)
);
BEGIN;
TRUNCATE hk_weekly_futu;
\copy hk_weekly_futu (code,trade_date,open,high,low,close,volume,turnover,pe_ratio) FROM '/tmp/hk/hk_weekly_all.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
SQL

echo "== 4. 授权只读角色 =="
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
GRANT SELECT ON hk_financials_futu, hk_daily_futu, hk_weekly_futu TO reader;
SQL

echo "== 5. 校验 =="
sudo -u postgres psql -d "$DB" -tA -c "
SELECT 'financials', count(*) FROM hk_financials_futu
UNION ALL SELECT 'daily', count(*) FROM hk_daily_futu
UNION ALL SELECT 'weekly', count(*) FROM hk_weekly_futu
UNION ALL SELECT 'daily_codes', count(DISTINCT code) FROM hk_daily_futu
UNION ALL SELECT 'daily_min_date', min(trade_date)::text FROM hk_daily_futu
UNION ALL SELECT 'daily_max_date', max(trade_date)::text FROM hk_daily_futu;"
echo "== done =="
