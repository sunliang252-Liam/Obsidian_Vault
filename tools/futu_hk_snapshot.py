# -*- coding: utf-8 -*-
"""futu_hk_snapshot.py — 批量拉港股最新行情快照（每批 ≤400 只），落 CSV 供 VPS 导入。"""
import csv
import json
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
EXE = os.path.join(os.environ["LOCALAPPDATA"], "FutuCLI", "bin", "futu.exe")
UNIVERSE = "wiki/_data/2026-12-06_港股富途行业板块成分.csv"
OUT = "wiki/_data/futu_hk_snapshot.csv"

codes = []
seen = set()
for r in csv.DictReader(open(UNIVERSE, encoding="utf-8-sig")):
    if r["stock_code"] not in seen:
        seen.add(r["stock_code"])
        codes.append(r["stock_code"])
print("universe", len(codes))

FIELDS = ["code", "sc_name", "data_date", "last_price", "prev_close_price", "open_price",
          "high_price", "low_price", "volume", "turnover", "turnover_rate", "pe_ratio",
          "pe_ttm_ratio", "pb_ratio", "dividend_ratio_ttm", "total_market_val",
          "circular_market_val", "issued_shares", "net_asset_per_share", "earning_per_share",
          "highest52weeks_price", "lowest52weeks_price", "beta", "bid_price", "ask_price",
          "bid_vol", "ask_vol", "amplitude", "suspension"]

rows = []
for i in range(0, len(codes), 400):
    chunk = codes[i:i + 400]
    for attempt in range(3):
        p = subprocess.run([EXE, "snapshot"] + chunk + ["--format", "json"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        txt = (p.stdout or "").strip()
        if txt.startswith("{"):
            try:
                j = json.loads(txt)
                lst = j.get("snapshot_list") or (j.get("data") or {}).get("snapshot_list") or []
                if lst:
                    rows.extend(lst)
                    break
            except json.JSONDecodeError:
                pass
        print(f"  批次 {i//400+1} 重试 {attempt+1}")
        time.sleep(3)
    print(f"批次 {i//400+1}: 累计 {len(rows)}", flush=True)
    time.sleep(0.5)

with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
print("rows", len(rows), "->", OUT)
