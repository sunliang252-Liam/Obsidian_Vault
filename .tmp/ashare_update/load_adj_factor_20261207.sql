BEGIN;
DELETE FROM adj_factor WHERE trade_date = '20261207';
\copy adj_factor (ts_code,trade_date,adj_factor) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/ashare_update/adj_factor_20261207.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
