\set ON_ERROR_STOP on
begin;

delete from stock_daily_hist   where trade_date >= '20261205';
delete from adj_factor         where trade_date >= '20261205';
delete from stk_limit          where trade_date >= '20261205';
delete from stk_daily_basic    where trade_date >= '2026-12-05';

\copy stock_daily_hist  from '/tmp/vps_push/stock_daily_hist.csv'  with (format csv, header true)
\copy adj_factor        from '/tmp/vps_push/adj_factor.csv'        with (format csv, header true)
\copy stk_limit         from '/tmp/vps_push/stk_limit.csv'         with (format csv, header true)
\copy stk_daily_basic   from '/tmp/vps_push/stk_daily_basic.csv'   with (format csv, header true)

commit;

select 'stock_daily_hist' as tbl, max(trade_date)::text as latest, count(*) filter (where trade_date >= '20261205') as new_rows from stock_daily_hist
union all
select 'adj_factor', max(trade_date)::text, count(*) filter (where trade_date >= '20261205') from adj_factor
union all
select 'stk_limit', max(trade_date)::text, count(*) filter (where trade_date >= '20261205') from stk_limit
union all
select 'stk_daily_basic', max(trade_date)::text, count(*) filter (where trade_date >= '2026-12-05') from stk_daily_basic;
