#!/bin/bash
# 在本机 WSL 的 Ubuntu 里装只读 SQL MCP 服务（ro-sql.service，:18080），供 Windows 侧 vps_query.py 使用
set -uo pipefail
B=/mnt/d/Workspace/Obsidian_Vault

echo "== 安装文件 =="
install -d /opt/fintech /etc/ro-sql /var/log/ro-sql
install -m 755 "$B/tools/ro_sql_server.py" /opt/fintech/ro_sql_server.py
CFG=/etc/ro-sql/config.json
if [ ! -f "$CFG" ]; then
  cat > "$CFG" <<'JSON'
{
  "db": "fintech_db",
  "host": "0.0.0.0",
  "port": 18080,
  "max_rows": 1000,
  "statement_timeout_ms": 15000,
  "per_min": 30,
  "per_day": 2000,
  "pg_role": "reader",
  "run_as_user": "postgres",
  "audit_log": "/var/log/ro-sql/audit.jsonl",
  "tokens": {}
}
JSON
fi
chmod 640 "$CFG"

echo "== systemd 单元 =="
cat > /etc/systemd/system/ro-sql.service <<'UNIT'
[Unit]
Description=Read-only SQL MCP for fintech_db (local WSL)
After=network.target postgresql.service
Requires=postgresql.service

[Service]
Type=simple
User=root
ExecStart=/usr/bin/python3 /opt/fintech/ro_sql_server.py serve --config /etc/ro-sql/config.json --host 0.0.0.0 --port 18080
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now ro-sql.service
sleep 2
systemctl is-active ro-sql.service

echo "== 生成令牌 =="
python3 /opt/fintech/ro_sql_server.py token add --person dsh-ingest --config "$CFG"

echo "== 本机自测 =="
TOKEN=$(python3 - "$CFG" <<'PY'
import json,sys
cfg=json.load(open(sys.argv[1],encoding='utf-8'))
print(len(cfg.get('tokens',{})))
PY
)
echo "  tokens=$TOKEN"
curl -s -o /dev/null -w "  GET /health -> HTTP %{http_code} (405=正常)\n" --max-time 5 http://127.0.0.1:18080/health
