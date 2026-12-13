#!/bin/bash
set -e
OUT=/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push
su postgres -c "psql -d fintech_db -c \"\\copy (select * from stock_daily_hist where trade_date >= '20261122' order by trade_date, ts_code) to '$OUT/stock_daily_hist.csv' with csv header\""
su postgres -c "psql -d fintech_db -c \"\\copy (select * from adj_factor where trade_date >= '20261122' order by trade_date, ts_code) to '$OUT/adj_factor.csv' with csv header\""
su postgres -c "psql -d fintech_db -c \"\\copy (select * from stk_limit where trade_date >= '20261122' order by trade_date, ts_code) to '$OUT/stk_limit.csv' with csv header\""
su postgres -c "psql -d fintech_db -c \"\\copy (select * from stk_daily_basic where trade_date >= '2026-11-22' order by trade_date, ts_code) to '$OUT/stk_daily_basic.csv' with csv header\""
