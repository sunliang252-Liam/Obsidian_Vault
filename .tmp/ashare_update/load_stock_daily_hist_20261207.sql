BEGIN;
DELETE FROM stock_daily_hist WHERE trade_date = '20261207';
\copy stock_daily_hist (ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/ashare_update/stock_daily_hist_20261207.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
