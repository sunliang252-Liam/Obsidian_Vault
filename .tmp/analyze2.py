# -*- coding: utf-8 -*-
import json, os, collections, glob, re

BASE = os.path.join(os.path.expanduser("~"), "Documents", "deepseek-harness",
                    "default-workspace", "reports", "ann-daily", "data", "market")
D = os.path.join(BASE, "2026-12-05")
out = []
def p(*a): out.append(" ".join(str(x) for x in a))

tl = json.load(open(os.path.join(D, "top_list.json"), encoding="utf-8"))
ti = json.load(open(os.path.join(D, "top_inst.json"), encoding="utf-8"))
bt = json.load(open(os.path.join(D, "block_trade.json"), encoding="utf-8"))

# 1) multi-board stocks: rows per stock-side
cnt = collections.Counter((r["ts_code"], r["side"]) for r in ti)
p("stock-sides with >5 rows:")
for (code, side), n in sorted(cnt.items(), key=lambda x: -x[1]):
    if n > 5:
        nm = next(r["name"] for r in tl if r["ts_code"] == code)
        p("  %s %s side=%s rows=%d" % (code, nm, side, n))

# 2) how many reasons per stock
reasons = collections.defaultdict(list)
for r in tl: reasons[r["ts_code"]].append(r["reason"])
p("stocks with >1 reason:", sum(1 for v in reasons.values() if len(v) > 1))
for c, v in reasons.items():
    if len(v) > 1:
        nm = next(r["name"] for r in tl if r["ts_code"] == c)
        p("  %s %s reasons=%d" % (c, nm, len(v)))

# 3) seat appearing in both sides with identical amounts
both = 0
by = collections.defaultdict(list)
for r in ti: by[(r["ts_code"], r["exalter"])].append(r)
for k, v in by.items():
    s0 = {(x["buy"], x["sell"]) for x in v if x["side"] == "0"}
    s1 = {(x["buy"], x["sell"]) for x in v if x["side"] == "1"}
    both += len(s0 & s1)
p("seat-stock pairs double-listed both sides:", both)

# 4) board / reason summary
p("reasons:")
for rs, n in collections.Counter(r["reason"] for r in tl).most_common():
    p("  %d  %s" % (n, rs))

# 5) top buyer seats -> stocks
seats = collections.defaultdict(lambda: {"buy":0,"sell":0,"stocks":collections.defaultdict(float)})
for r in ti:
    s = seats[r["exalter"]]
    s["buy"] += r["buy"] or 0; s["sell"] += r["sell"] or 0
    s["stocks"][r["ts_code"]] += (r["buy"] or 0) - (r["sell"] or 0)
name = {r["ts_code"]: r["name"] for r in tl}
p("top seats and their stocks:")
for ex, s in sorted(seats.items(), key=lambda x: -(x[1]["buy"]-x[1]["sell"]))[:8]:
    st = sorted(((round(v/1e4), name.get(k, k)) for k, v in s["stocks"].items()), key=lambda z: -z[0])[:6]
    p("  [%+8.0f] %s" % ((s["buy"]-s["sell"])/1e4, ex))
    p("             ", st)
p("bottom seats and their stocks:")
for ex, s in sorted(seats.items(), key=lambda x: (x[1]["buy"]-x[1]["sell"]))[:8]:
    st = sorted(((round(v/1e4), name.get(k, k)) for k, v in s["stocks"].items()), key=lambda z: z[0])[:6]
    p("  [%+8.0f] %s" % ((s["buy"]-s["sell"])/1e4, ex))
    p("             ", st)

# 6) overlap with 12-05 announcements
ann = open(os.path.join("raw", "daily", "2026-12-05_公告机会日报-盘后.md"), encoding="utf-8").read()
p("LHB stocks mentioned in 12-05 ann report:")
for r in tl:
    if r["name"] in ann:
        p("  ", r["ts_code"], r["name"], r["reason"])

with open(".tmp/analysis2_out.txt", "w", encoding="utf-8") as fh: fh.write("\n".join(out))
print("ok")
