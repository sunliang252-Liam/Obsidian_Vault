# -*- coding: utf-8 -*-
"""hk_dim_export.py — 把本地的港股"维度表/快照表"整理成与 VPS 表结构一致的 CSV。

VPS 上这三张表原来只在旧机的数据库里，迁到阿里云时需要能重建，因此从本库
`wiki/_data/` 的富途原始拉取结果重新生成（不依赖旧机）：

    输入                            → 输出（可用于 \\copy）
    wiki/_data/2026-12-06_港股富途行业板块.csv       → .tmp/hk_industry_plates.csv
    wiki/_data/2026-12-06_港股富途行业板块成分.csv   → .tmp/hk_industry_members.csv
    wiki/_data/futu_hk_snapshot.csv                  → .tmp/hk_quote_snapshot.csv

用法:
    python tools/hk_dim_export.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "wiki" / "_data"
OUT = ROOT / ".tmp"

PLATES_IN = DATA / "2026-12-06_港股富途行业板块.csv"
MEMBERS_IN = DATA / "2026-12-06_港股富途行业板块成分.csv"
SNAP_IN = DATA / "futu_hk_snapshot.csv"

PLATES_OUT = OUT / "hk_industry_plates.csv"
MEMBERS_OUT = OUT / "hk_industry_members.csv"
SNAP_OUT = OUT / "hk_quote_snapshot.csv"


def num(v):
    if v in (None, "", "null", "None"):
        return ""
    try:
        return float(v)
    except (TypeError, ValueError):
        return ""


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def export_plates() -> None:
    plates = read_csv(PLATES_IN)
    members = read_csv(MEMBERS_IN)
    count: dict[str, int] = {}
    for m in members:
        count[m["plate_code"]] = count.get(m["plate_code"], 0) + 1
    seen = set()
    with PLATES_OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["plate_code", "plate_name", "stock_count"])
        for p in plates:
            pc = p["plate_code"]
            if pc in seen:
                continue
            seen.add(pc)
            w.writerow([pc, p["plate_name"], count.get(pc, 0)])
    print(f"板块 → {PLATES_OUT.name}: {len(seen)} 个")


def export_members() -> None:
    members = read_csv(MEMBERS_IN)
    seen = set()
    with MEMBERS_OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["stock_code", "stock_name", "plate_code", "plate_name"])
        for m in members:
            sc = m["stock_code"]
            if sc in seen:  # 每只股票只归一个板块
                continue
            seen.add(sc)
            w.writerow([sc, m.get("stock_name", ""), m["plate_code"], m.get("plate_name", "")])
    print(f"成分 → {MEMBERS_OUT.name}: {len(seen)} 只")


def export_snapshot() -> None:
    rows = read_csv(SNAP_IN)
    seen = set()
    with SNAP_OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["stock_code", "stock_name", "price", "pe", "pb", "dividend_yield",
                    "market_cap", "high_52w", "low_52w", "beta", "data_date"])
        for r in rows:
            sc = r["code"]
            if sc in seen:
                continue
            seen.add(sc)
            w.writerow([
                sc, r.get("sc_name", ""),
                num(r.get("last_price")),
                num(r.get("pe_ratio")),
                num(r.get("pb_ratio")),
                num(r.get("dividend_ratio_ttm")),
                num(r.get("total_market_val")),
                num(r.get("highest52weeks_price")),
                num(r.get("lowest52weeks_price")),
                num(r.get("beta")),
                (r.get("data_date") or "").strip(),
            ])
    print(f"快照 → {SNAP_OUT.name}: {len(seen)} 只")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for p in (PLATES_IN, MEMBERS_IN, SNAP_IN):
        if not p.exists():
            raise SystemExit(f"缺少输入文件: {p}")
    export_plates()
    export_members()
    export_snapshot()
    return 0


if __name__ == "__main__":
    sys.exit(main())
