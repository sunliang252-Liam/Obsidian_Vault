BEGIN;
DELETE FROM stock_top_list WHERE trade_date = '20261211';
\copy stock_top_list (trade_date,ts_code,name,close,pct_change,turnover_rate,amount,l_sell,l_buy,l_amount,net_amount,net_rate,amount_rate,float_values,reason) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/lhb_update/stock_top_list_20261211.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
