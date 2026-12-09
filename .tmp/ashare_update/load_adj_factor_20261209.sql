BEGIN;
DELETE FROM adj_factor WHERE trade_date = '20261209';
\copy adj_factor (ts_code,trade_date,adj_factor) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/ashare_update/adj_factor_20261209.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
