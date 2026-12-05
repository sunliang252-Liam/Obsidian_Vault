# -*- coding: utf-8 -*-
"""检查富途港股行业映射与本地港股财报的覆盖重叠。"""
import csv
import sys
from collections import Counter

sys.path.insert(0, "tools")
from vps_query import load_config, call_tool  # noqa: E402

cfg = load_config()
syms = set()
last = ""
while True:
    sql = ("select distinct symbol from hk_income_statement "
           "where report_date='2025-12-31' and symbol > '" + last + "' "
           "order by symbol limit 1000")
    d = call_tool(cfg, "query_sql", {"sql": sql})
    rows = d.get("rows") or []
    for r in rows:
        syms.add(r[0])
    if len(rows) < 1000:
        break
    last = rows[-1][0]
print("本地 FY2025 有利润表 symbol 数:", len(syms))

fmap = {}
for r in csv.DictReader(open("wiki/_data/2026-12-06_港股富途行业板块成分.csv", encoding="utf-8-sig")):
    fmap.setdefault(r["stock_code"], []).append(r["plate_name"])
print("富途行业分类股票数:", len(fmap))


def to_local(code: str) -> str:
    return str(int(code.split(".")[1])).zfill(4) + ".HK"


hit = sum(1 for c in fmap if to_local(c) in syms)
print("能对上本地 FY2025 财报:", hit, f"({hit / len(fmap) * 100:.1f}%)")

cnt = Counter(p for v in fmap.values() for p in v)
print("板块数:", len(cnt), "| 成分>=5只的板块:", sum(1 for v in cnt.values() if v >= 5))
print("前8大板块:", cnt.most_common(8))
