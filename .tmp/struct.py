# -*- coding: utf-8 -*-
import json, os, collections

BASE = os.path.join(os.path.expanduser("~"), "Documents", "deepseek-harness",
                    "default-workspace", "reports", "ann-daily", "data", "market")
D = os.path.join(BASE, "2026-12-05")
ti = json.load(open(os.path.join(D, "top_inst.json"), encoding="utf-8"))
out = []
def p(*a): out.append(" ".join(str(x) for x in a))

def num(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0

AGG_INST = "机构专用"
AGG_NORTH = ("沪股通专用", "深股通专用")
AGG_RETAIL = ("自然人", "中小投资者", "其他自然人")

# profile.py exact dedup + net_buy
seen, rows = set(), []
for r in ti:
    k = (r.get("ts_code"), r.get("exalter"), round(num(r.get("buy")), 2), round(num(r.get("sell")), 2))
    if k in seen: continue
    seen.add(k); rows.append(r)
p("rows after profile dedup:", len(rows))

struct = collections.defaultdict(float)
for r in rows:
    ex = (r.get("exalter") or "").strip()
    net = num(r.get("net_buy"))
    if ex == AGG_INST: struct["机构专用"] += net
    elif ex in AGG_NORTH: struct["北向"] += net
    elif ex in AGG_RETAIL: struct["散户集合"] += net
    elif any(k in ex for k in ("证券","营业部","分公司","交易单元")): struct["营业部"] += net
    else: struct["其他(未归类)"] += net
for k, v in struct.items(): p(k, round(v/1e4))

# split north
north = collections.defaultdict(lambda:[0.0,0.0])
for r in rows:
    ex=(r.get("exalter") or "").strip()
    if ex in AGG_NORTH:
        north[ex][0]+=num(r.get("buy")); north[ex][1]+=num(r.get("sell"))
for k,(b,s) in north.items(): p(k,"buy_wan",round(b/1e4),"sell_wan",round(s/1e4),"net_wan",round((b-s)/1e4))

# check net_buy consistency
bad = sum(1 for r in rows if abs(num(r.get("net_buy")) - (num(r.get("buy"))-num(r.get("sell")))) > 1)
p("rows where net_buy != buy-sell:", bad, "of", len(rows))

with open(".tmp/struct_out.txt","w",encoding="utf-8") as f: f.write("\n".join(out))
print("ok")
