#!/bin/bash
su postgres -c "psql -d fintech_db -Atc \"select table_name || '|' || ordinal_position || '|' || column_name || '|' || data_type from information_schema.columns where table_name in ('stock_daily_hist','adj_factor','stk_limit','stk_daily_basic') order by table_name, ordinal_position\""
