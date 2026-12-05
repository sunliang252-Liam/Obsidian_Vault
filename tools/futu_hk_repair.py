# -*- coding: utf-8 -*-
"""futu_hk_repair.py — 纯富途单源：修复首轮抓取的静默失败（限频被吞）。

背景：首轮 futu_hk_pull.py / futu_hk_daily.py 的 call() 只读 stdout，
遇到 stderr 的 `[RATE_LIMIT] too many requests, retry after Ns` 时拿到空串，
重试 3 次后返回 {}，被上层当作「无数据」记账 —— 造成
  财报 1591/2497 假失败、日 K 2398/2497 假失败。
另外 history-kline 有「每个新标的占一个 7 天配额槽」的账户级配额（已用 99 个），
所以全市场只能用 `futu kline`（返回最近 370 根，无配额），日 K 覆盖约 1.5 年。

本脚本：
1. 正确解析 stderr 的 RATE_LIMIT / retry-after，全局惩罚式退避，不再吞错；
2. `--what financials`  : 只补「无有效记录」的股票（三张表，最新 FY）
3. `--what kline`       : 全市场日 K（370 根）+ 周 K（370 根，约 7 年）
   周 K 用于补足长周期，日 K 受配额限制只能给最新 370 根。

用法:
    python tools/futu_hk_repair.py --what financials --workers 4
    python tools/futu_hk_repair.py --what kline --workers 4

输出:
    wiki/_data/futu_hk_financials_fix.jsonl      补抓的财报（断点续跑）
    .tmp/futu_hk_kline_daily.csv                 code,trade_date,open,high,low,close,volume,turnover,pe_ratio
    .tmp/futu_hk_kline_weekly.csv                同上（周线）
    .tmp/futu_hk_kline_done.jsonl                {"code":..., "d":0|1, "w":0|1}
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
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
FIN_OLD = ROOT / "wiki" / "_data" / "futu_hk_financials.jsonl"
FIN_FIX = ROOT / "wiki" / "_data" / "futu_hk_financials_fix.jsonl"
KD_DAILY = ROOT / ".tmp" / "futu_hk_kline_daily.csv"
KD_WEEKLY = ROOT / ".tmp" / "futu_hk_kline_weekly.csv"
KD_DONE = ROOT / ".tmp" / "futu_hk_kline_done.jsonl"

FIELDS = ["code", "trade_date", "open", "high", "low", "close",
          "volume", "turnover", "pe_ratio"]

# ---- 全局令牌桶 + 惩罚式退避 ------------------------------------------------
_lock = threading.Lock()
_next_slot = 0.0          # 下一次允许发包的 monotonic 时间
_interval = 0.35          # 起始 约 170 次/分（会被服务端 retry-after 校准）
_penalty_until = 0.0      # 服务端要求静默到的 monotonic 时间
_stats = {"ok": 0, "rate_hit": 0, "other_err": 0}


def _reserve() -> None:
    global _next_slot, _penalty_until
    with _lock:
        now = time.monotonic()
        start = max(_next_slot, _penalty_until, now)
        _next_slot = start + _interval
        wait = start - now
    if wait > 0:
        time.sleep(wait)


def _penalize(seconds: float) -> None:
    global _penalty_until
    with _lock:
        until = time.monotonic() + seconds
        if until > _penalty_until:
            _penalty_until = until


RETRY_AFTER = re.compile(r"retry after (\d+)s")


def call(args: list[str], tries: int = 12) -> dict | None:
    """返回解析后的 JSON；None 表示「服务端明确无数据/标的无效」；失败抛异常。"""
    for k in range(tries):
        _reserve()
        p = subprocess.run([str(EXE)] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (p.stdout or "").strip()
        err = (p.stderr or "").strip()
        if out.startswith("{"):
            try:
                j = json.loads(out)
            except json.JSONDecodeError:
                j = None
            if j is not None:
                c = j.get("ret_code", j.get("code"))
                if c in (-11, -13):
                    _stats["rate_hit"] += 1
                    _penalize(6 * (k + 1))
                    continue
                _stats["ok"] += 1
                return j
        if "[RATE_LIMIT]" in err:
            _stats["rate_hit"] += 1
            m = RETRY_AFTER.search(err)
            wait = (int(m.group(1)) + 1) if m else 5 * (k + 1)
            _penalize(wait)
            continue
        if "[INVALID_SYMBOL]" in err or "symbol not found" in err:
            return None
        _stats["other_err"] += 1
        time.sleep(2 * (k + 1))
    raise RuntimeError("call failed after retries: %s" % " ".join(args))


# ---- 财报 -------------------------------------------------------------------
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


def pull_fin(code: str) -> dict:
    out = {"code": code}
    reports = {}
    for st, key in ((1, "income"), (2, "balance"), (3, "cashflow")):
        j = call(["financials", code, "--statement-type", str(st),
                  "--count", "10", "--format", "json"])
        if j is None:
            return {"code": code, "error": "invalid_symbol"}
        rl = (j.get("data") or {}).get("report_list") or []
        fy = latest_fy(rl)
        if not fy:
            return {"code": code, "error": "no_fy_report", "statement": key}
        reports[key] = fy

    inc, bal, cf = items(reports["income"]), items(reports["balance"]), items(reports["cashflow"])
    rev = pick(inc, "Total Revenue", "Operating Revenue")
    np_parent = pick(inc, "Net Income to Parent Company", "Net Income to Common Stockholders", "Net Profit")
    op_profit = pick(inc, "Operating Profit")
    equity = pick(bal, "Stockholders' Equity", "Total Equity")
    ocf = pick(cf, "Operating Cash Flow")
    pfa = pick(cf, "Purchase of Fixed Assets")
    pia = pick(cf, "Purchase of Intangible Assets")
    da = pick(cf, "Depreciation and Amortization")
    capex = 0.0 if (pfa is not None or pia is not None) else None
    if capex is not None:
        for x in (pfa, pia):
            if x is not None:
                capex += abs(x)
    fcf = (ocf - capex) if (ocf is not None and capex is not None) else None

    out.update({
        "name": reports["income"].get("name") or "",
        "fy": reports["income"].get("fiscal_year"),
        "period": reports["income"].get("period_text"),
        "currency": reports["income"].get("currency_code"),
        "standards": reports["income"].get("accounting_standards"),
        "revenue": rev, "net_profit": np_parent, "operating_profit": op_profit,
        "equity": equity, "ocf": ocf, "capex": capex, "fcf": fcf, "da": da,
        "ebitda": (op_profit + da) if (op_profit is not None and da is not None) else None,
    })
    if not rev and not equity:
        return {"code": code, "error": "no_core_fields"}
    return out


# ---- K 线 -------------------------------------------------------------------
def parse_bar(code: str, b: dict, ktype: str) -> dict:
    d = str(b.get("date") or "")
    if len(d) == 8:
        d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return {
        "code": code, "trade_date": d,
        "open": b.get("open_price", b.get("open")), "high": b.get("high_price", b.get("high")),
        "low": b.get("low_price", b.get("low")), "close": b.get("close_price", b.get("close")),
        "volume": b.get("volume"), "turnover": b.get("turnover"),
        "pe_ratio": b.get("pe", b.get("pe_ratio")),
    }


def pull_kline(code: str) -> tuple[list[dict], list[dict]]:
    daily, weekly = [], []
    for ktype, bucket in ((2, daily), (3, weekly)):
        j = call(["kline", code, "--ktype", str(ktype), "--num", "370", "--format", "json"])
        if j is None:
            raise RuntimeError("invalid symbol")
        for b in (j.get("kline_list") or []):
            bucket.append(parse_bar(code, b, ktype))
    return daily, weekly


# ---- main -------------------------------------------------------------------
def load_universe() -> list[str]:
    codes, seen = [], set()
    for r in csv.DictReader(UNIVERSE.open(encoding="utf-8-sig")):
        c = r["stock_code"]
        if c not in seen:
            seen.add(c)
            codes.append(c)
    return codes


def run_financials(workers: int, limit: int = 0) -> int:
    codes = load_universe()
    if limit:
        codes = codes[:limit]
    good, bad = set(), {}
    for path in (FIN_OLD, FIN_FIX):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not r or not r.get("code"):
                continue
            if r.get("error"):
                bad[r["code"]] = r["error"]
            else:
                good.add(r["code"])
    todo = [c for c in codes if c not in good]
    print(f"财报：总数 {len(codes)} | 有效 {len(good)} | 待补 {len(todo)}", flush=True)

    lock = threading.Lock()
    t0 = time.time()
    n = 0
    with FIN_FIX.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(pull_fin, c): c for c in todo}
        for fut in as_completed(futs):
            code = futs[fut]
            try:
                row = fut.result()
            except Exception as e:  # noqa: BLE001
                row = {"code": code, "error": "call_failed: " + str(e)[:120]}
            with lock:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                n += 1
                if n % 25 == 0:
                    el = max(time.time() - t0, 1e-9)
                    rate = n / el * 60
                    print(f"财报进度 {n}/{len(todo)} | {rate:.1f} 只/分 | "
                          f"限频命中 {_stats['rate_hit']} | ETA {(len(todo)-n)/max(rate,1e-9):.0f} 分钟",
                          flush=True)
    print(f"财报补抓完成：{n} 只，耗时 {(time.time()-t0)/60:.1f} 分钟，"
          f"限频命中 {_stats['rate_hit']} 次", flush=True)
    return 0


def run_kline(workers: int, limit: int = 0) -> int:
    codes = load_universe()
    if limit:
        codes = codes[:limit]
    done = set()
    if KD_DONE.exists():
        for line in KD_DONE.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if r.get("code") and r.get("d") and r.get("w"):
                    done.add(r["code"])
            except Exception:
                pass
    todo = [c for c in codes if c not in done]
    print(f"K线：总数 {len(codes)} | 已完成 {len(done)} | 待拉 {len(todo)}", flush=True)

    new_d = not KD_DAILY.exists()
    new_w = not KD_WEEKLY.exists()
    fd = KD_DAILY.open("a", encoding="utf-8", newline="")
    fw = KD_WEEKLY.open("a", encoding="utf-8", newline="")
    wd = csv.DictWriter(fd, fieldnames=FIELDS)
    ww = csv.DictWriter(fw, fieldnames=FIELDS)
    if new_d:
        wd.writeheader()
    if new_w:
        ww.writeheader()

    lock = threading.Lock()
    t0 = time.time()
    n = 0

    def work(code):
        try:
            d, w = pull_kline(code)
            return code, d, w, None
        except Exception as e:  # noqa: BLE001
            return code, [], [], str(e)[:150]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(work, c): c for c in todo}
        for fut in as_completed(futs):
            code, d, w, err = fut.result()
            with lock:
                wd.writerows(d)
                ww.writerows(w)
                fd.flush()
                fw.flush()
                KD_DONE.open("a", encoding="utf-8").write(json.dumps(
                    {"code": code, "d": 1 if d else 0, "w": 1 if w else 0, "err": err}) + "\n")
                n += 1
                if n % 25 == 0:
                    el = max(time.time() - t0, 1e-9)
                    rate = n / el * 60
                    print(f"K线进度 {n}/{len(todo)} | {rate:.1f} 只/分 | "
                          f"限频命中 {_stats['rate_hit']} | 取到日K标的累计 | "
                          f"ETA {(len(todo)-n)/max(rate,1e-9):.0f} 分钟", flush=True)
    fd.close()
    fw.close()
    print(f"K线补抓完成：{n} 只，耗时 {(time.time()-t0)/60:.1f} 分钟，"
          f"限频命中 {_stats['rate_hit']} 次", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", choices=["financials", "kline"], required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--interval", type=float, default=0.35,
                    help="全局最小发包间隔（秒），0.35≈171次/分，1.8≈33次/分")
    args = ap.parse_args()
    global _interval
    _interval = args.interval
    if args.what == "financials":
        return run_financials(args.workers)
    return run_kline(args.workers, args.limit)


if __name__ == "__main__":
    sys.exit(main())
