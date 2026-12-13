\copy (select * from stock_daily_hist where trade_date >= '20261123' order by trade_date, ts_code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/stock_daily_hist.csv' with csv header
\copy (select * from adj_factor where trade_date >= '20261123' order by trade_date, ts_code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/adj_factor.csv' with csv header
\copy (select * from stk_limit where trade_date >= '20261123' order by trade_date, ts_code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/stk_limit.csv' with csv header
\copy (select * from stk_daily_basic where trade_date >= '2026-11-23' order by trade_date, ts_code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/stk_daily_basic.csv' with csv header
\copy (select * from stock_top_list where trade_date >= '20261123' order by trade_date, ts_code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/stock_top_list.csv' with csv header
\copy (select * from stock_top_inst where trade_date >= '20261123' order by trade_date, ts_code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/stock_top_inst.csv' with csv header
\copy (select * from hk_daily_futu where trade_date >= '2026-11-23' order by trade_date, code) to '/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push/hk_daily_futu.csv' with csv header
