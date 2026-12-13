\pset fieldsep '|'
select table_name, ordinal_position, column_name, data_type
from information_schema.columns
where table_name in ('stock_top_list','stock_top_inst','hk_daily_futu')
order by table_name, ordinal_position;
