\set ON_ERROR_STOP on
begin;
delete from stock_daily_hist where trade_date >= '20261124';
delete from adj_factor where trade_date >= '20261124';
delete from stk_limit where trade_date >= '20261124';
delete from stk_daily_basic where trade_date >= '2026-11-24';
delete from stock_top_list where trade_date >= '20261124';
delete from stock_top_inst where trade_date >= '20261124';
delete from hk_daily_futu where trade_date >= '2026-11-24';
\copy stock_daily_hist from '/tmp/vps_push/stock_daily_hist.csv' with (format csv, header true)
\copy adj_factor from '/tmp/vps_push/adj_factor.csv' with (format csv, header true)
\copy stk_limit from '/tmp/vps_push/stk_limit.csv' with (format csv, header true)
\copy stk_daily_basic from '/tmp/vps_push/stk_daily_basic.csv' with (format csv, header true)
\copy stock_top_list from '/tmp/vps_push/stock_top_list.csv' with (format csv, header true)
\copy stock_top_inst from '/tmp/vps_push/stock_top_inst.csv' with (format csv, header true)
\copy hk_daily_futu from '/tmp/vps_push/hk_daily_futu.csv' with (format csv, header true)
commit;
select 'stock_daily_hist' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '20261124') as n from stock_daily_hist union all select 'adj_factor' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '20261124') as n from adj_factor union all select 'stk_limit' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '20261124') as n from stk_limit union all select 'stk_daily_basic' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '2026-11-24') as n from stk_daily_basic union all select 'stock_top_list' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '20261124') as n from stock_top_list union all select 'stock_top_inst' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '20261124') as n from stock_top_inst union all select 'hk_daily_futu' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '2026-11-24') as n from hk_daily_futu;
