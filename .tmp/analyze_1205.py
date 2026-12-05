# -*- coding: utf-8 -*-
import json, os, collections, statistics

BASE = os.path.join(os.path.expanduser("~"), "Documents", "deepseek-harness",
                    "default-workspace", "reports", "ann-daily", "data", "market")
out = []
def p(*a):
    out.append(" ".join(str(x) for x in a))

def load(d, f):
    with open(os.path.join(BASE, d, f), encoding="utf-8") as fh:
        return json.load(fh)

# ---------- 1. cross-directory consistency ----------
for d in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-05"):
    try:
        tl = load(d, "top_list.json"); ti = load(d, "top_inst.json"); bt = load(d, "block_trade.json")
        p("DIR", d, "top_list", len(tl), "top_inst", len(ti), "block", len(bt),
          "data_dates", sorted({x["trade_date"] for x in tl}))
    except Exception as e:
        p("DIR", d, "ERR", e)

# do 12-01 and 12-02 share identical content?
a = load("2026-12-01", "top_list.json"); b = load("2026-12-02", "top_list.json")
p("12-01 vs 12-02 top_list identical:", a == b)

# ---------- 2. 2026-12-05 dir (actually 12-04 session) ----------
tl = load("2026-12-05", "top_list.json")
ti = load("2026-12-05", "top_inst.json")
bt = load("2026-12-05", "block_trade.json")

# dedup exact rows
seen = set(); ded = []
for r in ti:
    k = (r["ts_code"], r["exalter"], r["side"], r["buy"], r["sell"])
    if k in seen: continue
    seen.add(k); ded.append(r)
p("top_inst raw", len(ti), "dedup", len(ded), "removed", len(ti) - len(ded))

# stocks
stocks = {r["ts_code"] for r in tl}
p("top_list rows", len(tl), "unique stocks", len(stocks))

def klass(name):
    if "机构专用" in name: return "机构专用"
    if "沪股通" in name: return "沪股通"
    if "深股通" in name: return "深股通"
    if "拉萨" in name: return "拉萨(散户集合)"
    if "自然人" in name or "中小投资者" in name: return "自然人/中小投资者"
    return "营业部"

for tag, rows in (("raw", ti), ("dedup", ded)):
    agg = collections.defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        k = klass(r["exalter"])
        agg[k][0] += r["buy"] or 0.0; agg[k][1] += r["sell"] or 0.0
    p("== class net (wan) [%s]" % tag)
    tot_net = 0
    for k, (bu, se) in sorted(agg.items(), key=lambda x: -(x[1][0]-x[1][1])):
        net = (bu - se) / 1e4; tot_net += net
        p("  %-16s buy %10.0f sell %10.0f net %+10.0f" % (k, bu/1e4, se/1e4, net))
    p("  TOTAL net", round(tot_net))

# seats in dedup
seats = collections.defaultdict(lambda: {"buy":0,"sell":0,"stocks":set()})
for r in ded:
    s = seats[r["exalter"]]; s["buy"] += r["buy"] or 0.0; s["sell"] += r["sell"] or 0.0; s["stocks"].add(r["ts_code"])
p("unique seats dedup", len(seats))
top = sorted(seats.items(), key=lambda x: -(x[1]["buy"]-x[1]["sell"]))[:10]
p("== top net buyers (dedup)")
for n, v in top:
    p("  %-40s net %+9.0f buy %9.0f sell %9.0f n=%d" % (n[:40], (v["buy"]-v["sell"])/1e4, v["buy"]/1e4, v["sell"]/1e4, len(v["stocks"])))
p("== top net sellers (dedup)")
for n, v in sorted(seats.items(), key=lambda x: (x[1]["buy"]-x[1]["sell"]))[:10]:
    p("  %-40s net %+9.0f buy %9.0f sell %9.0f n=%d" % (n[:40], (v["buy"]-v["sell"])/1e4, v["buy"]/1e4, v["sell"]/1e4, len(v["stocks"])))

# block trade
p("== block trades: n=", len(bt), "amount(wan)=", round(sum(x["amount"] for x in bt)))
# premium/discount needs close price: use top_list close if available
close = {r["ts_code"]: r["close"] for r in tl}
prem = []
for x in bt:
    c = close.get(x["ts_code"])
    if c: prem.append((x["price"]/c - 1) * 100)
if prem:
    p("  premium vs close: n=%d mean=%.2f%% median=%.2f%% 折价笔数=%d 溢价=%d 平=%d" % (
        len(prem), statistics.mean(prem), statistics.median(prem),
        sum(1 for v in prem if v < -0.05), sum(1 for v in prem if v > 0.05),
        sum(1 for v in prem if abs(v) <= 0.05)))

# per stock net: top_list net vs sum seats
sn = collections.Counter()
for r in ded: sn[r["ts_code"]] += (r["net_buy"] or 0.0)
mism = [(r["ts_code"], r["name"], round(r["net_amount"]/1e4), round(sn[r["ts_code"]]/1e4))
        for r in tl if abs(r["net_amount"] - sn[r["ts_code"]]) > 1]
p("== top_list net vs seats-sum mismatch count:", len(mism), "of", len(tl))
for m in mism[:10]: p("   ", m)

# top stocks by net
p("== top stocks net (top_list)")
for r in sorted(tl, key=lambda x: -x["net_amount"])[:12]:
    p("  %s %s %+.1f%% net %+8.0f wan reason=%s" % (r["ts_code"], r["name"], r["pct_change"], r["net_amount"]/1e4, r["reason"]))

with open(".tmp/analysis_out.txt", "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print("ok", len(out))

