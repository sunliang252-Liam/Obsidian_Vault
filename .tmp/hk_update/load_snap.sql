BEGIN;
TRUNCATE hk_quote_snapshot;
\copy hk_quote_snapshot (stock_code,stock_name,price,pe,pb,dividend_yield,market_cap,high_52w,low_52w,beta,data_date) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/hk_update/hk_quote_snapshot_today.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
