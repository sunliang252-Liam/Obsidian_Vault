# -*- coding: utf-8 -*-
"""tushare_lhb_update.py — 用 Tushare 补齐/更新本机库的龙虎榜数据。

目标表（本机 fintech_db）：
    stock_top_list    ← top_list   每日龙虎榜个股明细
    stock_top_inst    ← top_inst   每日龙虎榜机构/营业部买卖明细

策略：按交易日增量，幂等（同一交易日先删后插）。
用法:
    python tools/tushare_lhb_update.py             # 自动补齐到最近交易日
    python tools/tushare_lhb_update.py --dates 20261207,20261208,20261209
    python tools/tushare_lhb_update.py --check     # 只报最新日期
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
TOKEN_PATH = Path.home() / ".dsh" / "config" / "tushare.json"
STAGING = ROOT / ".tmp" / "lhb_update"
WSL_DIR = "/mnt/d/Workspace/Obsidian_Vault/.tmp/lhb_update"
DB = "fintech_db"

TABLES = {
    "stock_top_list": (
        "top_list",
        ["trade_date", "ts_code", "name", "close", "pct_change", "turnover_rate",
         "amount", "l_sell", "l_buy", "l_amount", "net_amount",
         "net_rate", "amount_rate", "float_values", "reason"],
    ),
    "stock_top_inst": (
        "top_inst",
        ["trade_date", "ts_code", "exalter", "side", "buy", "sell",
         "net_buy", "buy_rate", "sell_rate", "reason"],
    ),
}
CHECK_TABLE = "stock_top_list"


def token() -> str:
    cfg = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    tok = cfg.get("token") or ""
    if not tok:
        raise SystemExit(f"没有 token: {TOKEN_PATH}")
    return tok


def api(tok: str, name: str, params: dict, fields: str) -> list[list]:
    body = json.dumps({"api_name": name, "token": tok, "params": params, "fields": fields}).encode()
    import urllib.request
    req = urllib.request.Request("http://api.tushare.pro", data=body,
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as r:
        j = json.loads(r.read().decode())
    if j.get("code") != 0:
        raise RuntimeError(f"{name} {params} 失败: {j.get('code')} {j.get('msg')}")
    return (j.get("data") or {}).get("items") or []


def q(sql: str) -> str:
    cfg = json.loads((Path.home() / ".dsh" / "config" / "ro_sql.json").read_text(encoding="utf-8"))
    import urllib.request
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "query_sql", "arguments": {"sql": sql}}}).encode()
    req = urllib.request.Request(cfg["base"], data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {cfg['token']}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as r:
        j = json.loads(r.read().decode())
    rows = (j["result"]["structuredContent"]["data"]["rows"] or [[]])
    return str(rows[0][0]) if rows and rows[0] else ""


def missing_dates(tok: str) -> list[str]:
    latest = q(f"select max(trade_date)::text from {CHECK_TABLE}")
    if not latest:
        raise SystemExit("读不到最新日期")
    today = date.today().strftime("%Y%m%d")
    rows = api(tok, "trade_cal", {"exchange": "SSE", "start_date": latest, "end_date": today},
               "cal_date,is_open")
    return sorted(r[0] for r in rows if str(r[1]) == "1" and r[0] != latest)


def load(tok: str, table: str, api_name: str, cols: list[str], d: str) -> int:
    items = api(tok, api_name, {"trade_date": d}, ",".join(cols))
    if not items:
        print(f"  {table} {d}: Tushare 无数据（当日可能无龙虎榜）")
        return 0
    # 按主键去重（同股同营业部可能因多条上榜原因重复返回）
    key_idx = [cols.index("ts_code")] if table == "stock_top_list" else \
              [cols.index("ts_code"), cols.index("exalter")]
    seen, uniq = set(), []
    for row in items:
        k = tuple(row[i] for i in key_idx)
        if k in seen:
            continue
        seen.add(k)
        uniq.append(row)
    items = uniq
    STAGING.mkdir(parents=True, exist_ok=True)
    csv_path = STAGING / f"{table}_{d}.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for row in items:
            w.writerow(["" if v is None else v for v in row])
    sql_path = STAGING / f"load_{table}_{d}.sql"
    sql_path.write_text(
        "BEGIN;\n"
        f"DELETE FROM {table} WHERE trade_date = '{d}';\n"
        f"\\copy {table} ({','.join(cols)}) FROM '{WSL_DIR}/{csv_path.name}' "
        "WITH (FORMAT csv, HEADER true, NULL '')\n"
        "COMMIT;\n", encoding="utf-8")
    cmd = f"su postgres -c \"psql -d {DB} -q -v ON_ERROR_STOP=1 -f '{WSL_DIR}/{sql_path.name}'\""
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c", cmd],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise SystemExit(f"入库失败 {table} {d}:\n{p.stdout}\n{p.stderr}")
    n = q(f"select count(*) from {table} where trade_date = '{d}'")
    print(f"  {table} {d}: 写入 {n} 行")
    return int(n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dates")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    tok = token()

    if args.check:
        for t in TABLES:
            print(t, q(f"select max(trade_date)::text from {t}"))
        return 0

    dates = ([x.strip() for x in args.dates.split(",")] if args.dates else missing_dates(tok))
    if not dates:
        print("没有需要补的交易日")
        return 0
    print(f"待补交易日: {dates}")
    for d in dates:
        for table, (api_name, cols) in TABLES.items():
            load(tok, table, api_name, cols, d)
        time.sleep(0.5)
    print("\n== 补完后最新日期 ==")
    for t in TABLES:
        print(f"  {t}: {q(f'select max(trade_date)::text from {t}')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
