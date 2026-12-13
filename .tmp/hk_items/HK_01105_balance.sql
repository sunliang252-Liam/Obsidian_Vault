BEGIN;
\copy hk_financial_items (symbol,report_date,statement_type,period_text,field_id,item_name,amount,yoy,value_type,currency) FROM '/mnt/d/Workspace/Obsidian_Vault/.tmp/hk_items/HK_01105_balance.csv' WITH (FORMAT csv, HEADER true, NULL '')
COMMIT;
