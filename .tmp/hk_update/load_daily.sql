BEGIN;
DELETE FROM hk_daily_futu WHERE trade_date = '2026-12-09';
\copy hk_daily_futu (code,trade_date,open,high,low,close,volume,turnover,pe_ratio) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/hk_update/hk_daily_today.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
