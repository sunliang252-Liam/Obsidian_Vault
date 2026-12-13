BEGIN;
DELETE FROM stk_limit WHERE trade_date = '20261211';
\copy stk_limit (trade_date,ts_code,up_limit,down_limit) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/ashare_update/stk_limit_20261211.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
