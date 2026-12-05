#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""vps_query.py — 通过 VPS 只读 SQL 服务（MCP）取数，纯标准库、零依赖。

服务端：ro-sql.service（/opt/fintech/repo/scripts/ro_sql_server.py）
        http://67.216.201.237:18080/mcp ，Bearer Token，PG 角色 reader 只读
        配额：2000 次/日、30 次/分；单次 max_rows=1000；语句超时 15s；逐条审计

令牌位置（不在本仓库内，勿提交）：
    ~/.dsh/config/ro_sql.json      {"base": "...", "token": "...", "person": "..."}
    可用环境变量 RO_SQL_CONFIG 指向其他路径

用法:
    python tools/vps_query.py tables                      # 列所有表 + 行数估计
    python tools/vps_query.py describe stock_daily_hist   # 看字段
    python tools/vps_query.py sql "SELECT ..." [选项]

选项:
    --format tsv|json|csv   默认 tsv（制表符分隔，便于贴进笔记/表格）
    --out PATH              同时写入文件（父目录自动创建）
    --max-rows N            本次最多取多少行（服务端上限 1000）
    --no-header             不输出表头

示例:
    python tools/vps_query.py sql "select ts_code, close, trade_date from stock_daily_hist where ts_code='600519.SH' order by trade_date desc limit 5"
    python tools/vps_query.py sql "select sw_l1, count(*) from sw_member group by 1 order by 2 desc" --format csv --out raw/daily/tmp.csv

约定:
    - 只允许 SELECT / WITH 开头的语句（客户端先拦一道；服务端本身也是只读角色）
    - 取数结果按 AGENTS.md 落 raw/，不要直接写 wiki/
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import urllib.request
from pathlib import Path


def load_config() -> dict:
    env = os.environ.get("RO_SQL_CONFIG")
    candidates = [Path(env)] if env else []
    candidates.append(Path.home() / ".dsh" / "config" / "ro_sql.json")
    for p in candidates:
        if p.is_file():
            cfg = json.loads(p.read_text(encoding="utf-8"))
            if cfg.get("base") and cfg.get("token"):
                return cfg
    raise SystemExit(
        "找不到 ro-sql 配置。请创建 ~/.dsh/config/ro_sql.json：\n"
        '  {"base": "http://67.216.201.237:18080/mcp", "token": "<your-token>"}\n'
        "（服务端签发：python scripts/ro_sql_server.py token add --person <name>）"
    )


def rpc(cfg: dict, method: str, params: dict | None = None, rpc_id: int = 1) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": rpc_id, "method": method,
                       "params": params or {}}).encode("utf-8")
    req = urllib.request.Request(
        cfg["base"], data=body,
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream",
                 "Authorization": f"Bearer {cfg['token']}"})
    # 强制直连：忽略环境变量里的 http(s)_proxy，避免被本机失效代理截走（2026-12-05）
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if "error" in payload:
        raise SystemExit(f"MCP 错误: {payload['error']}")
    return payload.get("result", {})


def call_tool(cfg: dict, name: str, arguments: dict) -> dict:
    result = rpc(cfg, "tools/call", {"name": name, "arguments": arguments}, rpc_id=2)
    if result.get("isError"):
        text = " ".join(c.get("text", "") for c in result.get("content", []))
        raise SystemExit(f"查询失败: {text}")
    sc = result.get("structuredContent") or {}
    data = sc.get("data")
    if data is None:  # 兼容只回 text 的实现
        text = " ".join(c.get("text", "") for c in result.get("content", []))
        data = json.loads(text)
    return data


def guard(sql: str) -> str:
    s = sql.strip().lstrip("(").lstrip()
    head = s.split(None, 1)[0].upper() if s else ""
    if head not in ("SELECT", "WITH", "SHOW", "EXPLAIN"):
        raise SystemExit(f"只允许只读查询，拒绝: {head or '(空语句)'}…")
    return sql


def render(data: dict, fmt: str, header: bool) -> str:
    cols = data.get("columns") or []
    rows = data.get("rows") or []
    buf = io.StringIO()
    if fmt == "json":
        return json.dumps({"columns": cols, "rows": rows,
                           "row_count": data.get("row_count"),
                           "truncated": data.get("truncated")},
                          ensure_ascii=False, indent=2)
    if fmt == "csv":
        w = csv.writer(buf, lineterminator="\n")
        if header:
            w.writerow(cols)
        w.writerows(rows)
        return buf.getvalue()
    if header:
        buf.write("\t".join(str(c) for c in cols) + "\n")
    for r in rows:
        buf.write("\t".join("" if v is None else str(v) for v in r) + "\n")
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser(description="VPS 只读 SQL 取数（MCP）")
    ap.add_argument("command", choices=["sql", "tables", "describe"])
    ap.add_argument("target", nargs="?", help="SQL 语句（sql）或表名（describe）")
    ap.add_argument("--format", default="tsv", choices=["tsv", "json", "csv"])
    ap.add_argument("--out")
    ap.add_argument("--max-rows", type=int, default=1000)
    ap.add_argument("--no-header", action="store_true")
    args = ap.parse_args()

    cfg = load_config()

    if args.command == "tables":
        data = call_tool(cfg, "query_sql", {"sql": (
            "select c.relname as table_name, c.reltuples::bigint as est_rows, "
            "pg_size_pretty(pg_total_relation_size(c.oid)) as size "
            "from pg_class c join pg_namespace n on n.oid=c.relnamespace "
            "where n.nspname='public' and c.relkind='r' order by 1")})
    elif args.command == "describe":
        if not args.target:
            raise SystemExit("describe 需要表名")
        t = args.target.replace("'", "''")
        data = call_tool(cfg, "query_sql", {"sql": (
            "select column_name, data_type from information_schema.columns "
            f"where table_schema='public' and table_name='{t}' order by ordinal_position")})
    else:
        if not args.target:
            raise SystemExit("sql 需要一条 SELECT 语句")
        data = call_tool(cfg, "query_sql", {"sql": guard(args.target)})

    out = render(data, args.format, not args.no_header)
    sys.stdout.write(out)
    if data.get("truncated"):
        sys.stderr.write(f"[提示] 结果被截断（服务端上限 {args.max_rows} 行），请加 LIMIT 或分批取\n")
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out, encoding="utf-8")
        sys.stderr.write(f"已写入 {p}（{data.get('row_count')} 行，{data.get('ms')} ms）\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
