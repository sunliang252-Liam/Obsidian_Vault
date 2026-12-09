#!/bin/bash
# 修复两张被旧库 schema 覆盖的表：hk_industry_plates / hk_quote_snapshot
set -uo pipefail
DB=fintech_db
B=/mnt/d/Workspace/Obsidian_Vault/.tmp

echo "== 现有列结构 =="
sudo -u postgres psql -d "$DB" -c "\d hk_industry_plates" | head -12
sudo -u postgres psql -d "$DB" -c "\d hk_quote_snapshot" | head -16

echo "== 重建为统一结构 =="
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
DROP TABLE IF EXISTS hk_industry_plates;
DROP TABLE IF EXISTS hk_quote_snapshot;
CREATE TABLE hk_industry_plates (
    plate_code text PRIMARY KEY, plate_name text NOT NULL, stock_count int,
    updated_at timestamptz DEFAULT now());
CREATE TABLE hk_quote_snapshot (
    stock_code text PRIMARY KEY, stock_name text, price numeric, pe numeric, pb numeric,
    dividend_yield numeric, market_cap numeric, high_52w numeric, low_52w numeric,
    beta numeric, data_date date, updated_at timestamptz DEFAULT now());
SQL

echo "== 导入 =="
sudo -u postgres psql -d "$DB" -q -v ON_ERROR_STOP=1 -c "\copy hk_industry_plates (plate_code,plate_name,stock_count) FROM '$B/hk_industry_plates.csv' WITH (FORMAT csv, HEADER true, NULL '')"
sudo -u postgres psql -d "$DB" -q -v ON_ERROR_STOP=1 -c "\copy hk_quote_snapshot (stock_code,stock_name,price,pe,pb,dividend_yield,market_cap,high_52w,low_52w,beta,data_date) FROM '$B/hk_quote_snapshot.csv' WITH (FORMAT csv, HEADER true, NULL '')"

echo "== 最终总览 =="
sudo -u postgres psql -d "$DB" -c "
select 'hk_industry_plates' t, count(*) n from hk_industry_plates
union all select 'hk_industry_members', count(*) from hk_industry_members
union all select 'hk_quote_snapshot', count(*) from hk_quote_snapshot
union all select 'hk_financials_futu', count(*) from hk_financials_futu
union all select 'hk_daily_futu', count(*) from hk_daily_futu
union all select 'hk_weekly_futu', count(*) from hk_weekly_futu
union all select 'stock_daily_hist', count(*) from stock_daily_hist
union all select 'adj_factor', count(*) from adj_factor
order by 1;"
sudo -u postgres psql -d "$DB" -tAc "select count(*) from information_schema.tables where table_schema='public'"
