# -*- coding: utf-8 -*-
"""futu_hk_daily_update.py — 用富途快照补港股"今天这一根"日 K，并刷新行情快照表。

快照（snapshot）一次可查 ≤400 只，返回 open/high/low/last_price/volume/turnover/pe 等，
正好够拼出当日日 K。2,497 只只需 7 次调用。

写入本机 WSL PostgreSQL / fintech_db：
    hk_daily_futu     追加当日一根（先删同日再插，幂等）
    hk_quote_snapshot 覆盖刷新（价格/PE/PB/市值/52周/Beta）

用法:
    python tools/futu_hk_daily_update.py            # 补最近一个交易日
    python tools/futu_hk_daily_update.py --dry      # 只打印不写库
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
EXE = Path(os.environ["LOCALAPPDATA"]) / "FutuCLI" / "bin" / "futu.exe"
UNIVERSE = ROOT / "wiki" / "_data" / "2026-12-06_港股富途行业板块成分.csv"
STAGING = ROOT / ".tmp" / "hk_update"
WSL_DIR = "/mnt/d/Workspace/Obsidian_Vault/.tmp/hk_update"
DB = "fintech_db"
BATCH = 400


def fetch_snapshots(codes: list[str]) -> list[dict]:
    rows: list[dict] = []
    for i in range(0, len(codes), BATCH):
        chunk = codes[i:i + BATCH]
        got = None
        for attempt in range(4):
            p = subprocess.run([str(EXE), "snapshot"] + chunk + ["--format", "json"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            txt = (p.stdout or "").strip()
            if txt.startswith("{"):
                try:
                    j = json.loads(txt)
                    lst = j.get("snapshot_list") or (j.get("data") or {}).get("snapshot_list") or []
                    if lst:
                        got = lst
                        break
                except json.JSONDecodeError:
                    pass
            print(f"  批次 {i // BATCH + 1} 第 {attempt + 1} 次失败，重试…", flush=True)
            time.sleep(3 + attempt * 2)
        if got:
            rows.extend(got)
        print(f"  批次 {i // BATCH + 1}/{-(-len(codes) // BATCH)}: 累计 {len(rows)}", flush=True)
        time.sleep(0.6)
    return rows


def num(v):
    return "" if v is None else v


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    codes, seen = [], set()
    for r in csv.DictReader(UNIVERSE.open(encoding="utf-8-sig")):
        c = r["stock_code"]
        if c not in seen:
            seen.add(c)
            codes.append(c)
    print(f"宇宙: {len(codes)} 只")

    snaps = fetch_snapshots(codes)
    print(f"拿到快照: {len(snaps)} 条")
    if not snaps:
        raise SystemExit("没拿到任何快照")

    # 当日日 K
    daily_rows = []
    date_counter: dict[str, int] = {}
    for s in snaps:
        d = str(s.get("data_date") or "")
        if len(d) == 8:
            d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        if not d:
            continue
        date_counter[d] = date_counter.get(d, 0) + 1
        daily_rows.append({
            "code": s.get("code"), "trade_date": d,
            "open": num(s.get("open_price")), "high": num(s.get("high_price")),
            "low": num(s.get("low_price")), "close": num(s.get("last_price")),
            "volume": num(s.get("volume")), "turnover": num(s.get("turnover")),
            "pe_ratio": num(s.get("pe_ratio")),
        })
    main_date = max(date_counter, key=date_counter.get)
    print(f"当日日期: {main_date}（{date_counter.get(main_date)} 只）")

    STAGING.mkdir(parents=True, exist_ok=True)
    daily_csv = STAGING / "hk_daily_today.csv"
    with daily_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["code", "trade_date", "open", "high", "low",
                                           "close", "volume", "turnover", "pe_ratio"])
        w.writeheader()
        w.writerows([r for r in daily_rows if r["trade_date"] == main_date])

    snap_csv = STAGING / "hk_quote_snapshot_today.csv"
    with snap_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["stock_code", "stock_name", "price", "pe", "pb", "dividend_yield",
                    "market_cap", "high_52w", "low_52w", "beta", "data_date"])
        for s in snaps:
            d = str(s.get("data_date") or "")
            if len(d) == 8:
                d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
            w.writerow([s.get("code"), s.get("sc_name") or s.get("name") or "",
                        num(s.get("last_price")), num(s.get("pe_ratio")), num(s.get("pb_ratio")),
                        num(s.get("dividend_ratio_ttm")), num(s.get("total_market_val")),
                        num(s.get("highest52weeks_price")), num(s.get("lowest52weeks_price")),
                        num(s.get("beta")), d])

    print(f"CSV: {daily_csv.name}, {snap_csv.name}")
    if args.dry:
        return 0

    d = main_date
    load_daily = STAGING / "load_daily.sql"
    load_daily.write_text(
        "BEGIN;\n"
        f"DELETE FROM hk_daily_futu WHERE trade_date = '{d}';\n"
        f"\\copy hk_daily_futu (code,trade_date,open,high,low,close,volume,turnover,pe_ratio) "
        f"FROM '{WSL_DIR}/{daily_csv.name}' WITH (FORMAT csv, HEADER true, NULL '')\n"
        "COMMIT;\n", encoding="utf-8")
    load_snap = STAGING / "load_snap.sql"
    load_snap.write_text(
        "BEGIN;\n"
        "TRUNCATE hk_quote_snapshot;\n"
        "\\copy hk_quote_snapshot (stock_code,stock_name,price,pe,pb,dividend_yield,market_cap,high_52w,low_52w,beta,data_date) "
        f"FROM '{WSL_DIR}/{snap_csv.name}' WITH (FORMAT csv, HEADER true, NULL '')\n"
        "COMMIT;\n", encoding="utf-8")

    for sql in (load_daily, load_snap):
        cmd = f"su postgres -c \"psql -d {DB} -q -v ON_ERROR_STOP=1 -f '{WSL_DIR}/{sql.name}'\""
        p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c", cmd],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise SystemExit(f"写库失败 {sql.name}: {p.stdout} {p.stderr}")
        print(f"  {sql.name} OK")

    # 校验
    import urllib.request
    cfg = json.loads((Path.home() / ".dsh" / "config" / "ro_sql.json").read_text(encoding="utf-8"))
    def q(sql):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": "query_sql", "arguments": {"sql": sql}}}).encode()
        req = urllib.request.Request(cfg["base"], data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {cfg['token']}"})
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open(req, timeout=60) as r:
            j = json.loads(r.read().decode())
        return (j["result"]["structuredContent"]["data"]["rows"] or [[]])[0]
    print("校验:", q(f"select count(*) from hk_daily_futu where trade_date='{d}'"),
          "根 | 快照:", q("select count(*) from hk_quote_snapshot"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
