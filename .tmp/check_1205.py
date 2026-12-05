# -*- coding: utf-8 -*-
import json, os, collections

D = os.path.join(os.path.expanduser("~"), "Documents", "deepseek-harness", "default-workspace",
                 "reports", "ann-daily", "data", "market", "2026-12-05")
out = []
def p(*a):
    out.append(" ".join(str(x) for x in a))

data = {}
for f in ("top_list.json", "top_inst.json", "block_trade.json"):
    with open(os.path.join(D, f), encoding="utf-8") as fh:
        data[f] = json.load(fh)

for f, recs in data.items():
    c = collections.Counter(r.get("trade_date") for r in recs)
    p(f, "rows:", len(recs), "dates:", dict(c))

# duplicates in top_inst
ti = data["top_inst.json"]
key = lambda r: (r["trade_date"], r["ts_code"], r["exalter"], r["side"], r["buy"], r["sell"])
dup = collections.Counter(key(r) for r in ti)
p("top_inst exact dup rows:", sum(v-1 for v in dup.values() if v > 1), "distinct:", len(dup))

# per stock/side sets
by = collections.defaultdict(list)
for r in ti:
    by[(r["ts_code"], r["side"])].append(r)
p("stocks in top_inst:", len({r["ts_code"] for r in ti}))
odd = [(k, len(v)) for k, v in by.items() if len(v) != 5]
p("stock-side groups not exactly 5:", len(odd), odd[:10])

# top_list duplicates and total
tl = data["top_list.json"]
p("top_list rows:", len(tl), "unique codes:", len({r['ts_code'] for r in tl}))
tdup = collections.Counter((r["ts_code"], r["trade_date"], r["reason"]) for r in tl)
p("top_list dup:", {k: v for k, v in tdup.items() if v > 1})

with open(".tmp/check_out.txt", "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print("done")
