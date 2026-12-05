# -*- coding: utf-8 -*-
"""futu_hk_pull.py — 纯富途单源：拉取港股 103 个行业板块成分股的三张财报（最新 FY）。

用法:
    python tools/futu_hk_pull.py                 # 全量（断点续跑）
    python tools/futu_hk_pull.py --limit 50      # 只跑前 50 只（测试）
    python tools/futu_hk_pull.py --workers 3     # 并发数（默认 3）

输出:
    wiki/_data/futu_hk_financials.jsonl   每只股票一行（最新 FY 的评分字段）
    wiki/_data/futu_hk_pull_progress.json 进度

限频：官方 100 请求/分钟（按 IP），脚本用全局 1.5 次/秒（90 次/分）留余量。
前置：本机 futu-cli 已登录（futu auth status = logged in）。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
EXE = Path(os.environ["LOCALAPPDATA"]) / "FutuCLI" / "bin" / "futu.exe"
UNIVERSE = ROOT / "wiki" / "_data" / "2026-12-06_港股富途行业板块成分.csv"
OUT = ROOT / "wiki" / "_data" / "futu_hk_financials.jsonl"
PROGRESS = ROOT / "wiki" / "_data" / "futu_hk_pull_progress.json"

_lock = threading.Lock()
_last_call = 0.0
MIN_INTERVAL = 1.0 / 1.5  # 90 req/min


def rate_limit() -> None:
    global _last_call
    with _lock:
        now = time.time()
        wait = _last_call + MIN_INTERVAL - now
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()


def call(args: list[str], retries: int = 3) -> dict:
    for k in range(retries):
        rate_limit()
        p = subprocess.run([str(EXE)] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        txt = (p.stdout or "").strip()
        if txt.startswith("{"):
            try:
                j = json.loads(txt)
            except json.JSONDecodeError:
                j = None
            if j is not None:
                code = j.get("ret_code", j.get("code"))
                if code in (-11, -13):
                    time.sleep(5 * (k + 1))
                    continue
                return j
        time.sleep(2 * (k + 1))
    return {}


def items(report: dict) -> dict:
    return {i.get("display_name"): i.get("data") for i in (report.get("item_list") or [])}


def latest_fy(report_list: list[dict]) -> dict | None:
    fy = [r for r in report_list if str(r.get("period_text", "")).endswith("/FY")]
    if not fy:
        return None
    return sorted(fy, key=lambda r: (r.get("fiscal_year") or 0, r.get("date_time") or 0))[-1]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def pick(m: dict, *names):
    for n in names:
        if m.get(n) is not None:
            return num(m.get(n))
    return None


def pull_one(code: str) -> dict | None:
    out = {"code": code}
    reports = {}
    for st, key in ((1, "income"), (2, "balance"), (3, "cashflow")):
        j = call(["financials", code, "--statement-type", str(st), "--count", "10", "--format", "json"])
        rl = (j.get("data") or {}).get("report_list") or []
        fy = latest_fy(rl)
        if not fy:
            return None
        reports[key] = fy
    inc = items(reports["income"])
    bal = items(reports["balance"])
    cf = items(reports["cashflow"])

    rev = pick(inc, "Total Revenue", "Operating Revenue")
    np_parent = pick(inc, "Net Income to Parent Company", "Net Income to Common Stockholders", "Net Profit")
    op_profit = pick(inc, "Operating Profit")
    equity = pick(bal, "Stockholders' Equity", "Total Equity")
    ocf = pick(cf, "Operating Cash Flow")
    pfa = pick(cf, "Purchase of Fixed Assets")
    pia = pick(cf, "Purchase of Intangible Assets")
    da = pick(cf, "Depreciation and Amortization")
    capex = 0.0
    for x in (pfa, pia):
        if x is not None:
            capex += abs(x)
    fcf = (ocf - capex) if ocf is not None else None

    out.update({
        "name": reports["income"].get("name") or "",
        "fy": reports["income"].get("fiscal_year"),
        "period": reports["income"].get("period_text"),
        "currency": reports["income"].get("currency_code"),
        "standards": reports["income"].get("accounting_standards"),
        "revenue": rev,
        "net_profit": np_parent,
        "operating_profit": op_profit,
        "equity": equity,
        "ocf": ocf,
        "capex": capex if (pfa is not None or pia is not None) else None,
        "fcf": fcf,
        "da": da,
        "ebitda": (op_profit + da) if (op_profit is not None and da is not None) else None,
    })
    if not rev or not equity:
        return None
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    codes = []
    seen = set()
    for r in csv.DictReader(UNIVERSE.open(encoding="utf-8-sig")):
        c = r["stock_code"]
        if c not in seen:
            seen.add(c)
            codes.append(c)
    if args.limit:
        codes = codes[: args.limit]

    done = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if r and r.get("code"):
                    done.add(r["code"])
            except Exception:
                pass
    todo = [c for c in codes if c not in done]
    print(f"总数 {len(codes)} | 已完成 {len(done)} | 待拉 {len(todo)}", flush=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    t0 = time.time()
    n_done = 0

    def work(code):
        try:
            row = pull_one(code)
            return row if row else {"code": code, "error": "no_financial_data"}
        except Exception as e:  # noqa: BLE001
            return {"code": code, "error": str(e)[:200]}

    with OUT.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(work, c): c for c in todo}
        for fut in as_completed(futs):
            row = fut.result()
            with lock:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                n_done += 1
                if n_done % 50 == 0:
                    el = time.time() - t0
                    rate = n_done / el * 60
                    eta = (len(todo) - n_done) / max(rate, 1e-9)
                    print(f"进度 {n_done}/{len(todo)} | {rate:.0f} 只/分 | ETA {eta:.0f} 分钟", flush=True)
                    PROGRESS.write_text(json.dumps({
                        "total": len(codes), "done": len(done) + n_done,
                        "rate_per_min": round(rate, 1), "eta_min": round(eta),
                        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }, ensure_ascii=False), encoding="utf-8")

    PROGRESS.write_text(json.dumps({
        "total": len(codes), "done": len(done) + n_done, "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, ensure_ascii=False), encoding="utf-8")
    print(f"完成：新增 {n_done}，总耗时 {(time.time()-t0)/60:.1f} 分钟", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
