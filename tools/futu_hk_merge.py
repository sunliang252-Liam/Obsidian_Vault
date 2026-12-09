# -*- coding: utf-8 -*-
"""futu_hk_merge.py — 把多轮抓取/修复的港股数据合并成可直接导入 VPS 的 CSV。

输入（全部来自富途单源）:
    wiki/_data/futu_hk_financials.jsonl        首轮财报（含假失败行）
    wiki/_data/futu_hk_financials_fix.jsonl    修复轮财报
    .tmp/futu_hk_daily.csv                     首轮日 K（99 只，3 年，来自 history-kline）
    .tmp/futu_hk_kline_daily.csv               修复轮日 K（370 根，来自 kline）
    .tmp/futu_hk_kline_weekly.csv              修复轮周 K（370 根 ≈ 7 年）
    wiki/_data/2026-12-06_港股富途行业板块成分.csv  宇宙（2,497 只）

输出:
    .tmp/hk_financials_all.csv   每只一行（最新 FY；无效记录剔除）
    .tmp/hk_daily_all.csv        code,trade_date,... （按 code+date 去重，保留更长历史）
    .tmp/hk_weekly_all.csv       同上（周线）

口径:
    - 财报：同一只股票多条记录时取 fiscal_year 最大者；有效=能读出 revenue 或 equity
    - 日 K：首轮 3 年数据优先保留（更长），修复轮 370 根补齐没有的股票
    - 周 K：只有修复轮有
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
UNIVERSE = ROOT / "wiki" / "_data" / "2026-12-06_港股富途行业板块成分.csv"
FIN_SOURCES = [ROOT / "wiki" / "_data" / "futu_hk_financials.jsonl",
               ROOT / "wiki" / "_data" / "futu_hk_financials_fix.jsonl"]
DAILY_SOURCES = [ROOT / ".tmp" / "futu_hk_daily.csv",
                 ROOT / ".tmp" / "futu_hk_kline_daily.csv"]
WEEKLY_SOURCES = [ROOT / ".tmp" / "futu_hk_kline_weekly.csv"]

FIN_OUT = ROOT / ".tmp" / "hk_financials_all.csv"
DAILY_OUT = ROOT / ".tmp" / "hk_daily_all.csv"
WEEKLY_OUT = ROOT / ".tmp" / "hk_weekly_all.csv"

FIN_FIELDS = ["code", "name", "fy", "period", "currency", "standards",
              "revenue", "net_profit", "operating_profit", "equity",
              "ocf", "capex", "fcf", "da", "ebitda"]
K_FIELDS = ["code", "trade_date", "open", "high", "low", "close",
            "volume", "turnover", "pe_ratio"]


def universe() -> list[str]:
    codes, seen = [], set()
    for r in csv.DictReader(UNIVERSE.open(encoding="utf-8-sig")):
        c = r["stock_code"]
        if c not in seen:
            seen.add(c)
            codes.append(c)
    return codes


def merge_financials(codes: list[str]) -> None:
    best: dict[str, dict] = {}
    for p in FIN_SOURCES:
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not d or not d.get("code") or d.get("error"):
                continue
            if d.get("revenue") is None and d.get("equity") is None:
                continue
            c = d["code"]
            cur = best.get(c)
            if cur is None or (d.get("fy") or 0) >= (cur.get("fy") or 0):
                best[c] = d
    missing = [c for c in codes if c not in best]
    with FIN_OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIN_FIELDS, extrasaction="ignore")
        w.writeheader()
        for c in codes:
            d = best.get(c)
            if d:
                w.writerow(d)
    print(f"财报 → {FIN_OUT.name}: {len(best)}/{len(codes)} 只（缺失 {len(missing)}）")
    if missing:
        print("  缺失样例:", ", ".join(missing[:10]))


def merge_kline(sources: list[Path], out: Path, label: str) -> None:
    rows: dict[tuple[str, str], dict] = {}
    per_code: dict[str, int] = {}
    for p in sources:
        if not p.exists():
            continue
        with p.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                key = (r["code"], r["trade_date"])
                if key not in rows:
                    rows[key] = {k: r.get(k) for k in K_FIELDS}
                    per_code[r["code"]] = per_code.get(r["code"], 0) + 1
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=K_FIELDS)
        w.writeheader()
        for key in sorted(rows):
            w.writerow(rows[key])
    counts = sorted(per_code.values())
    med = counts[len(counts) // 2] if counts else 0
    print(f"{label} → {out.name}: {len(rows):,} 行 / {len(per_code):,} 只 "
          f"（每只根数 中位 {med}，最少 {counts[0] if counts else 0}，最多 {counts[-1] if counts else 0}）")


def main() -> int:
    codes = universe()
    print(f"宇宙：{len(codes):,} 只")
    merge_financials(codes)
    merge_kline(DAILY_SOURCES, DAILY_OUT, "日K")
    merge_kline(WEEKLY_SOURCES, WEEKLY_OUT, "周K")
    return 0


if __name__ == "__main__":
    sys.exit(main())
