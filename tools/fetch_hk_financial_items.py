# -*- coding: utf-8 -*-
"""fetch_hk_financial_items.py — 把港股三表的**科目级明细**全量入库（富途单源）。

背景：`hk_balance_sheet` 等汇总表只有 5 个字段，回答不了"负债里都是什么类型"。
本脚本把富途 `financials` 返回的 item_list（每个科目一行）落成长表：

    hk_financial_items(symbol, report_date, statement_type, period_text,
                       field_id, item_name, amount, yoy, value_type, currency)

用法:
    python tools/fetch_hk_financial_items.py --symbols HK.09999     # 只拉网易
    python tools/fetch_hk_financial_items.py --all --pages 2        # 全市场（2,497 只）
    python tools/fetch_hk_financial_items.py --all --dry            # 只看要拉多少

断点续跑：.tmp/hk_fin_items_done.jsonl（symbol + statement_type 完成即记录）
限频：全局约 80 次/分（富途上限 100/分）
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
EXE = Path(os.environ["LOCALAPPDATA"]) / "FutuCLI" / "bin" / "futu.exe"
UNIVERSE = ROOT / "wiki" / "_data" / "2026-12-06_港股富途行业板块成分.csv"
STAGING = ROOT / ".tmp" / "hk_items"
DONE = ROOT / ".tmp" / "hk_fin_items_done.jsonl"
WSL_DIR = "/mnt/d/Workspace/Obsidian_Vault/.tmp/hk_items"
DB = "fintech_db"
STMT = {1: "income", 2: "balance", 3: "cashflow"}
FIELDS = ["symbol", "report_date", "statement_type", "period_text",
          "field_id", "item_name", "amount", "yoy", "value_type", "currency"]

_last = 0.0
MIN_INTERVAL = 0.75  # 80 次/分


def rate_limit() -> None:
    global _last
    wait = _last + MIN_INTERVAL - time.time()
    if wait > 0:
        time.sleep(wait)
    _last = time.time()


def call(args: list[str], retries: int = 5) -> dict:
    for k in range(retries):
        rate_limit()
        p = subprocess.run([str(EXE)] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        txt = (p.stdout or "").strip()
        err = (p.stderr or "").strip()
        if txt.startswith("{"):
            try:
                j = json.loads(txt)
            except json.JSONDecodeError:
                j = None
            if j is not None:
                c = j.get("ret_code", j.get("code"))
                if c in (-11, -13) or "RATE_LIMIT" in err:
                    time.sleep(5 * (k + 1))
                    continue
                return j
        time.sleep(2 * (k + 1))
    return {}


def ms_to_date(ms) -> str | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000 + 8 * 3600, tz=timezone.utc).date().isoformat()
    except Exception:
        return None


def fetch_statement(symbol: str, stype: int, pages: int) -> list[dict]:
    rows: list[dict] = []
    next_key = None
    for _ in range(pages):
        args = ["financials", symbol, "--statement-type", str(stype),
                "--count", "10", "--format", "json"]
        if next_key:
            args += ["--next-key", next_key]
        j = call(args)
        rl = (j.get("data") or {}).get("report_list") or []
        for r in rl:
            rd = ms_to_date(r.get("date_time"))
            if not rd:
                continue
            cur = r.get("currency_code") or ""
            for it in (r.get("item_list") or []):
                rows.append({
                    "symbol": symbol,
                    "report_date": rd,
                    "statement_type": stype,
                    "period_text": r.get("period_text") or "",
                    "field_id": it.get("field_id"),
                    "item_name": it.get("display_name") or "",
                    "amount": it.get("data"),
                    "yoy": it.get("yoy"),
                    "value_type": it.get("value_type") or "",
                    "currency": cur,
                })
        pg = j.get("pagination") or {}
        next_key = pg.get("next_key")
        if not pg.get("has_more") or not next_key:
            break
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    uniq = []
    for r in rows:
        k = (r.get("symbol"), r.get("report_date"), r.get("statement_type"), r.get("field_id"))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    rows = uniq
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in FIELDS})


def load_csv(path: Path) -> int:
    sqlfile = path.with_suffix(".sql")
    sqlfile.write_text(
        "BEGIN;\n"
        f"\\copy hk_financial_items ({','.join(FIELDS)}) FROM '{WSL_DIR}/{path.name}' "
        "WITH (FORMAT csv, HEADER true, NULL '')\n"
        "COMMIT;\n", encoding="utf-8")
    cmd = f"su postgres -c \"psql -d {DB} -q -v ON_ERROR_STOP=1 -f '{WSL_DIR}/{sqlfile.name}'\""
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c", cmd],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise SystemExit(f"入库失败 {path.name}:\n{p.stdout}\n{p.stderr}")
    return 0


def ensure_table() -> None:
    ddl = """
CREATE TABLE IF NOT EXISTS hk_financial_items (
    symbol         text        NOT NULL,
    report_date    date        NOT NULL,
    statement_type smallint    NOT NULL,
    period_text    text,
    field_id       int         NOT NULL,
    item_name      text        NOT NULL,
    amount         numeric,
    yoy            numeric,
    value_type     text,
    currency       text,
    updated_at     timestamptz DEFAULT now(),
    PRIMARY KEY (symbol, report_date, statement_type, field_id)
);
CREATE INDEX IF NOT EXISTS idx_hkfi_name ON hk_financial_items (item_name);
CREATE INDEX IF NOT EXISTS idx_hkfi_symbol_date ON hk_financial_items (symbol, report_date);
GRANT SELECT ON hk_financial_items TO reader;
"""
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-c",
                        f"su postgres -c \"psql -d {DB} -q -v ON_ERROR_STOP=1 -c \\\"{ddl}\\\"\""],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise SystemExit(f"建表失败:\n{p.stdout}\n{p.stderr}")


def universe() -> list[str]:
    codes, seen = [], set()
    for r in csv.DictReader(UNIVERSE.open(encoding="utf-8-sig")):
        c = r["stock_code"]
        if c not in seen:
            seen.add(c)
            codes.append(c)
    return codes


def load_done() -> set[tuple[str, int]]:
    done: set[tuple[str, int]] = set()
    if DONE.exists():
        for line in DONE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                done.add((r["symbol"], int(r["statement_type"])))
            except Exception:
                pass
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", help="逗号分隔，如 HK.09999,HK.00700")
    ap.add_argument("--all", action="store_true", help="全市场（2,497 只）")
    ap.add_argument("--pages", type=int, default=2, help="每张表翻页数（每页 10 期）")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    if args.symbols:
        symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    elif args.all:
        symbols = universe()
    else:
        raise SystemExit("需要 --symbols 或 --all")

    done = load_done()
    todo = [(s, st) for s in symbols for st in (1, 2, 3) if (s, st) not in done]
    print(f"标的 {len(symbols)} 只 | 已完成 {len(done)} 个(标的,表) 组合 | 待拉 {len(todo)} 个")
    if args.dry:
        print("预计调用约", len(todo) * args.pages, "次，约", round(len(todo) * args.pages / 80, 1), "分钟")
        return 0

    ensure_table()
    print("表 hk_financial_items 就绪")
    t0 = time.time()
    n = 0
    for symbol, stype in todo:
        rows = fetch_statement(symbol, stype, args.pages)
        if rows:
            name = f"{symbol.replace('.', '_')}_{STMT[stype]}.csv"
            f = STAGING / name
            write_csv(f, rows)
            load_csv(f)
            try:
                f.unlink()
                f.with_suffix(".sql").unlink()
            except OSError:
                pass
        with DONE.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"symbol": symbol, "statement_type": stype,
                                 "rows": len(rows)}) + "\n")
        n += 1
        if n % 20 == 0:
            el = max(time.time() - t0, 1e-9)
            rate = n / el * 60
            eta = (len(todo) - n) / max(rate, 1e-9)
            print(f"进度 {n}/{len(todo)} | {rate:.1f} 组/分 | ETA {eta:.0f} 分钟", flush=True)
    print(f"完成：{n} 个组合，耗时 {(time.time()-t0)/60:.1f} 分钟")
    return 0


if __name__ == "__main__":
    sys.exit(main())
