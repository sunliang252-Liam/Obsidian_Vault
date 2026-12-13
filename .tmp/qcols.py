import subprocess, sys
sql = ("select table_name || '.' || column_name || '|' || data_type "
       "from information_schema.columns "
       "where table_name in ('stock_top_list','stock_top_inst') "
       "order by table_name, ordinal_position")
cmd = "su postgres -c \"psql -d fintech_db -tAc \\\"" + sql + "\\\"\""
p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c", cmd],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
sys.stdout.reconfigure(encoding="utf-8")
print(p.stdout)
print(p.stderr[:300] if p.stderr else "", file=sys.stderr)
