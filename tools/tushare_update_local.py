# -*- coding: utf-8 -*-
"""tushare_update_local.py — 用 Tushare 补本机库缺失的 A 股行情数据。

数据源：Tushare 官方 HTTP API（http://api.tushare.pro），token 读 ~/.dsh/config/tushare.json
目标库：本机 WSL 里的 PostgreSQL 16 / fintech_db（通过 wsl.exe 调 psql）

补的表（按交易日增量，幂等：先按日期删除再 COPY）：
    stock_daily_hist   daily
    adj_factor         adj_factor
    stk_limit          stk_limit
    stk_daily_basic    daily_basic（取 close/turnover_rate/pe_ttm/pb/total_mv）

用法:
    python tools/tushare_update_local.py                      # 自动算缺的交易日并补到最近交易日
    python tools/tushare_update_local.py --dates 20261207,20261208,20261209
    python tools/tushare_update_local.py --check              # 只报表最新日期，不写库
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
TOKEN_PATH = Path.home() / ".dsh" / "config" / "tushare.json"
STAGING = ROOT / ".tmp" / "ashare_update"
WSL_DIR = "/mnt/d/Workspace/Obsidian_Vault/.tmp/ashare_update"
DB = "fintech_db"

# 表 → (Tushare 接口, 字段顺序, 目标表列, 日期列类型)
TABLES = {
    "stock_daily_hist": (
        "daily",
        ["ts_code", "trade_date", "open", "high", "low", "close", "pre_close", "change", "pct_chg", "vol", "amount"],
        ["ts_code", "trade_date", "open", "high", "low", "close", "pre_close", "change", "pct_chg", "vol", "amount"],
    ),
    "adj_factor": (
        "adj_factor",
        ["ts_code", "trade_date", "adj_factor"],
        ["ts_code", "trade_date", "adj_factor"],
    ),
    "stk_limit": (
        "stk_limit",
        ["trade_date", "ts_code", "up_limit", "down_limit"],
        ["trade_date", "ts_code", "up_limit", "down_limit"],
    ),
    "stk_daily_basic": (
        "daily_basic",
        ["ts_code", "trade_date", "close", "turnover_rate", "pe_ttm", "pb", "total_mv"],
        ["ts_code", "trade_date", "close", "turnover_rate", "pe_ttm", "pb", "total_mv"],
    ),
}


def token() -> str:
    cfg = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
    tok = cfg.get("token") or ""
    if not tok:
        raise SystemExit(f"没有 token: {TOKEN_PATH}")
    return tok


def api(tok: str, name: str, params: dict, fields: str) -> list[list]:
    body = json.dumps({"api_name": name, "token": tok, "params": params, "fields": fields}).encode()
    req = urllib.request.Request("http://api.tushare.pro", data=body,
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as r:
        j = json.loads(r.read().decode())
    if j.get("code") != 0:
        raise SystemExit(f"Tushare {name} {params} 失败: {j.get('code')} {j.get('msg')}")
    data = j.get("data") or {}
    return data.get("items") or []


def wsl(cmd: str) -> None:
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c", cmd],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise SystemExit(f"WSL 命令失败\n{cmd}\n{p.stdout}\n{p.stderr}")


def psql(sql: str) -> str:
    tmp = Path(tempfile.gettempdir()) / "q.sql"
    tmp.write_text(sql, encoding="utf-8")
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c",
                        "su postgres -c \"psql -d fintech_db -tA -f /mnt/c/Users/"
                        + str(Path.home().name) + "/AppData/Local/Temp/q.sql\""],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout or "") + (p.stderr or "")


def query_scalar(sql: str) -> str:
    """用 ro_sql 走 HTTP（简单可靠），失败则返回空。"""
    cfg_path = Path.home() / ".dsh" / "config" / "ro_sql.json"
    if not cfg_path.exists():
        return ""
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "query_sql", "arguments": {"sql": sql}}}).encode()
    req = urllib.request.Request(cfg["base"], data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {cfg['token']}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as r:
        j = json.loads(r.read().decode())
    rows = (j.get("result") or {}).get("structuredContent", {}).get("data", {}).get("rows") or []
    return str(rows[0][0]) if rows and rows[0] else ""


def missing_dates(tok: str) -> list[str]:
    """从库里最新日期算到今天之间，Tushare 交易日历里未入库的日期。"""
    latest = query_scalar("select max(trade_date)::text from stock_daily_hist").replace("-", "")
    if not latest:
        raise SystemExit("读不到 stock_daily_hist 最新日期")
    today = date.today().strftime("%Y%m%d")
    rows = api(tok, "trade_cal", {"exchange": "SSE", "start_date": latest, "end_date": today},
               "cal_date,is_open")
    return sorted(r[0] for r in rows if str(r[1]) == "1" and r[0] != latest)


def write_csv(path: Path, table: str, cols: list[str], items: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for row in items:
            out = []
            for c, v in zip(cols, row):
                if v is None:
                    out.append("")
                elif table == "stock_daily_hist" and c == "vol":
                    # 目标表 vol 是 bigint，Tushare 返回的"手"可能带小数
                    out.append(str(int(round(float(v)))))
                else:
                    out.append(v)
            w.writerow(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dates", help="逗号分隔的 yyyymmdd；缺省=自动算")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    tok = token()
    if args.check:
        for t in TABLES:
            print(t, query_scalar(f"select max(trade_date)::text from {t}"))
        return 0

    dates = ([d.strip() for d in args.dates.split(",")] if args.dates else missing_dates(tok))
    if not dates:
        print("没有需要补的交易日")
        return 0
    print(f"待补交易日: {dates}")

    for d in dates:
        for table, (api_name, fields, cols) in TABLES.items():
            items = api(tok, api_name, {"trade_date": d}, ",".join(fields))
            if not items:
                print(f"  {table} {d}: Tushare 无数据，跳过")
                continue
            f = STAGING / f"{table}_{d}.csv"
            write_csv(f, table, cols, items)
            collist = ",".join(cols)
            # 用 SQL 脚本文件包住 BEGIN/DELETE/\copy/COMMIT，保证幂等且失败可回滚
            sqlfile = STAGING / f"load_{table}_{d}.sql"
            sqlfile.write_text(
                "BEGIN;\n"
                f"DELETE FROM {table} WHERE trade_date = '{d}';\n"
                f"\\copy {table} ({collist}) FROM '{WSL_DIR}/{f.name}' WITH (FORMAT csv, HEADER true, NULL '')\n"
                "COMMIT;\n",
                encoding="utf-8")
            cmd = (f"su postgres -c \"psql -d {DB} -q -v ON_ERROR_STOP=1 "
                   f"-f '{WSL_DIR}/{sqlfile.name}'\"")
            wsl(cmd)
            n = query_scalar(f"select count(*) from {table} where trade_date = '{d}'")
            print(f"  {table} {d}: 写入 {n} 行")

    print("\n== 补完后最新日期 ==")
    for t in TABLES:
        print(f"  {t}: {query_scalar(f'select max(trade_date)::text from {t}')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
