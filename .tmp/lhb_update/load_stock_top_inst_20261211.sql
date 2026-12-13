BEGIN;
DELETE FROM stock_top_inst WHERE trade_date = '20261211';
\copy stock_top_inst (trade_date,ts_code,exalter,side,buy,sell,net_buy,buy_rate,sell_rate,reason) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/lhb_update/stock_top_inst_20261211.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
