# -*- coding: utf-8 -*-
"""JK JSONL -> CSV（供 VPS \copy 导入）。跳过空行/错误行。"""
import csv
import json

COLS = ["code", "name", "fy", "period", "currency", "standards", "revenue",
        "net_profit", "operating_profit", "equity", "ocf", "capex", "fcf", "da", "ebitda"]

rows = []
bad = 0
for line in open("wiki/_data/futu_hk_financials.jsonl", encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        bad += 1
        continue
    if not isinstance(r, dict) or "code" not in r:
        bad += 1
        continue
    rows.append(r)

with open("wiki/_data/futu_hk_financials.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)

print("csv rows", len(rows), "bad", bad)
