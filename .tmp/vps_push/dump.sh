#!/bin/bash
# 把本机 PG16 里 2026-12-05 之后的行情数据导出成 CSV，供推送到 VPS
set -e
OUT=/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push
mkdir -p "$OUT"
run() { su postgres -c "psql -d fintech_db -tAc \"$1\""; }

echo "[1/4] stock_daily_hist"
su postgres -c "psql -d fintech_db -c \"\\copy (select * from stock_daily_hist where trade_date >= '20261205' order by trade_date, ts_code) to '$OUT/stock_daily_hist.csv' with csv header\""

echo "[2/4] adj_factor"
su postgres -c "psql -d fintech_db -c \"\\copy (select * from adj_factor where trade_date >= '20261205' order by trade_date, ts_code) to '$OUT/adj_factor.csv' with csv header\""

echo "[3/4] stk_limit"
su postgres -c "psql -d fintech_db -c \"\\copy (select * from stk_limit where trade_date >= '20261205' order by trade_date, ts_code) to '$OUT/stk_limit.csv' with csv header\""

echo "[4/4] stk_daily_basic"
su postgres -c "psql -d fintech_db -c \"\\copy (select * from stk_daily_basic where trade_date >= '2026-12-05' order by trade_date, ts_code) to '$OUT/stk_daily_basic.csv' with csv header\""

echo "=== 导出行数 ==="
for f in stock_daily_hist adj_factor stk_limit stk_daily_basic; do
  printf "  %-20s %s 行  %s\n" "$f" "$(($(wc -l < "$OUT/$f.csv") - 1))" "$(du -h "$OUT/$f.csv" | cut -f1)"
done
