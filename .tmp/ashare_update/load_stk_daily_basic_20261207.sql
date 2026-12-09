BEGIN;
DELETE FROM stk_daily_basic WHERE trade_date = '20261207';
\copy stk_daily_basic (ts_code,trade_date,close,turnover_rate,pe_ttm,pb,total_mv) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/ashare_update/stk_daily_basic_20261207.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
