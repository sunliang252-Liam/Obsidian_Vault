# -*- coding: utf-8 -*-
import json, os, collections, statistics

BASE = os.path.join(os.path.expanduser("~"), "Documents", "deepseek-harness",
                    "default-workspace", "reports", "ann-daily", "data", "market")
D = os.path.join(BASE, "2026-12-05")
out = []
def p(*a): out.append(" ".join(str(x) for x in a))

tl = json.load(open(os.path.join(D, "top_list.json"), encoding="utf-8"))
ti = json.load(open(os.path.join(D, "top_inst.json"), encoding="utf-8"))
bt = json.load(open(os.path.join(D, "block_trade.json"), encoding="utf-8"))
daily = json.load(open(os.path.join(D, "daily.json"), encoding="utf-8"))

p("daily.json rows", len(daily), "dates", sorted({r.get("trade_date") for r in daily}))
p("daily sample keys", list(daily[0].keys()))

# unique counts under keys
for keyname, key in {
    "code+seat+side": lambda r: (r["ts_code"], r["exalter"], r["side"]),
    "code+seat+side+amounts": lambda r: (r["ts_code"], r["exalter"], r["side"], r["buy"], r["sell"]),
    "code+seat+amounts": lambda r: (r["ts_code"], r["exalter"], r["buy"], r["sell"]),
}.items():
    p("unique", keyname, "=", len({key(r) for r in ti}))

# block duplicates
bk = collections.Counter((r["ts_code"], r["price"], r["vol"], r["amount"], r.get("buyer"), r.get("seller")) for r in bt)
p("block rows", len(bt), "unique", len(bk), "dups", {k: v for k, v in bk.items() if v > 1})

# block premium using daily close
close = {r["ts_code"]: r.get("close") for r in daily}
prem = []
for r in bt:
    c = close.get(r["ts_code"])
    if c: prem.append((r["price"] / c - 1) * 100)
p("block premium n=%d mean=%.2f median=%.2f 折价=%d 溢价=%d 平=%d" % (
    len(prem), statistics.mean(prem), statistics.median(prem),
    sum(1 for x in prem if x < -0.5), sum(1 for x in prem if x > 0.5),
    sum(1 for x in prem if abs(x) <= 0.5)))
p("block total wan", sum(r["amount"] for r in bt))
# block buyers
bb = collections.Counter()
for r in bt: bb[(r.get("buyer") or "")[:20]] += r["amount"]
p("block top buyers:", [(k, round(v)) for k, v in bb.most_common(6)])

# top_list aggregate
p("top_list: stocks=%d rows=%d 涨停(>=9.8)=%d 跌停<=-9.8=%d" % (
    len({r['ts_code'] for r in tl}), len(tl),
    sum(1 for r in tl if r['pct_change'] >= 9.8), sum(1 for r in tl if r['pct_change'] <= -9.8)))
p("LHB 总净买入(按代码去重后简单相加,万)=", round(sum(r['net_amount'] for r in tl) / 1e4))

# by board
def board(code):
    c = code[:6]
    if c.startswith(("688", "689")): return "科创板"
    if c.startswith(("300", "301")): return "创业板"
    if c.startswith(("8", "4", "9")): return "北交所"
    return "主板"
bc = collections.Counter(board(r["ts_code"]) for r in tl)
p("board distribution:", dict(bc))

# per-stock reasons grouped: net by stock dedup
sn = collections.defaultdict(float)
for r in tl: sn[r["ts_code"]] += r["net_amount"]
p("unique stocks net top:", [(r["ts_code"], round(sn[r["ts_code"]]/1e4)) for r in sorted(tl, key=lambda x: -sn[x['ts_code']])[:5]])

with open(".tmp/analysis3_out.txt", "w", encoding="utf-8") as fh: fh.write("\n".join(out))
print("ok")
