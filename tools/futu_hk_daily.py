# -*- coding: utf-8 -*-
"""futu_hk_daily.py — 纯富途单源：拉取港股 3 年日 K（前复权），落 CSV 供 VPS 导入。

用法:
    python tools/futu_hk_daily.py                # 全量（断点续跑）
    python tools/futu_hk_daily.py --limit 20
    python tools/futu_hk_daily.py --workers 8

输出:
    .tmp/futu_hk_daily.csv         code,trade_date,open,high,low,close,volume,turnover,pe_ratio
    .tmp/futu_hk_daily_done.jsonl  已完成的股票（断点续跑）

限频：90 请求/分钟（官方上限 100/分，按 IP）。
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
OUT = ROOT / ".tmp" / "futu_hk_daily.csv"
DONE = ROOT / ".tmp" / "futu_hk_daily_done.jsonl"

MIN_INTERVAL = 1.0 / 1.5
_lock = threading.Lock()
_last = 0.0


def rate_limit() -> None:
    global _last
    with _lock:
        wait = _last + MIN_INTERVAL - time.time()
        if wait > 0:
            time.sleep(wait)
        _last = time.time()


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


def pull_one(code: str) -> list[dict]:
    rows: list[dict] = []
    next_time = None
    for _page in range(3):
        args = ["history-kline", code, "--ktype", "2", "--num", "370", "--format", "json"]
        if next_time:
            args += ["--next-time", str(next_time)]
        j = call(args)
        d = j.get("data") or {}
        bars = d.get("kline_list") or []
        for b in bars:
            dte = str(b.get("date") or "")
            if len(dte) == 8:
                dte = f"{dte[:4]}-{dte[4:6]}-{dte[6:]}"
            rows.append({
                "code": code, "trade_date": dte,
                "open": b.get("open"), "high": b.get("high"), "low": b.get("low"),
                "close": b.get("close"), "volume": b.get("volume"),
                "turnover": b.get("turnover"), "pe_ratio": b.get("pe_ratio"),
            })
        next_time = d.get("next_time")
        if not next_time or len(rows) >= 730:
            break
    # 去重 + 只保留最近 3 个自然年
    if not rows:
        return rows
    import datetime as _dt
    uniq = {r["trade_date"]: r for r in rows}
    rows = sorted(uniq.values(), key=lambda r: r["trade_date"])
    max_d = _dt.date.fromisoformat(rows[-1]["trade_date"])
    cutoff = (max_d - _dt.timedelta(days=1095)).isoformat()
    rows = [r for r in rows if r["trade_date"] >= cutoff]
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    codes = []
    seen = set()
    for r in csv.DictReader(UNIVERSE.open(encoding="utf-8-sig")):
        if r["stock_code"] not in seen:
            seen.add(r["stock_code"])
            codes.append(r["stock_code"])
    if args.limit:
        codes = codes[: args.limit]

    done = set()
    if DONE.exists():
        for line in DONE.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["code"])
            except Exception:
                pass
    todo = [c for c in codes if c not in done]
    print(f"总数 {len(codes)} | 已完成 {len(done)} | 待拉 {len(todo)}", flush=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    new_file = not OUT.exists()
    fh = OUT.open("a", encoding="utf-8", newline="")
    writer = csv.DictWriter(fh, fieldnames=["code", "trade_date", "open", "high", "low",
                                            "close", "volume", "turnover", "pe_ratio"])
    if new_file:
        writer.writeheader()
    lock = threading.Lock()
    t0 = time.time()
    n = 0

    def work(code):
        try:
            return code, pull_one(code), None
        except Exception as e:  # noqa: BLE001
            return code, [], str(e)[:200]

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(work, c) for c in todo]
        for fut in as_completed(futs):
            code, rows, err = fut.result()
            with lock:
                writer.writerows(rows)
                fh.flush()
                DONE.open("a", encoding="utf-8").write(json.dumps({"code": code, "err": err}) + "\n")
                n += 1
                if n % 50 == 0:
                    el = time.time() - t0
                    rate = n / el * 60
                    print(f"进度 {n}/{len(todo)} | {rate:.1f} 只/分 | ETA {(len(todo)-n)/max(rate,1e-9):.0f} 分钟", flush=True)
    fh.close()
    print(f"完成：新增 {n} 只，耗时 {(time.time()-t0)/60:.1f} 分钟", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
