\pset footer off
select format('select %L as tbl, max(trade_date)::text as latest from %I', table_name, table_name)
from information_schema.columns
where column_name = 'trade_date' and table_schema = 'public'
order by table_name
\gexec
