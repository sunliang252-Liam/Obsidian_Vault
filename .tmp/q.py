import json, os
b=os.path.join(os.path.expanduser("~"),"Documents","deepseek-harness","default-workspace","reports","ann-daily","data","market")
for d in ("2026-12-01","2026-12-03","2026-12-05"):
    tl=json.load(open(os.path.join(b,d,"top_list.json"),encoding="utf-8"))
    bt=json.load(open(os.path.join(b,d,"block_trade.json"),encoding="utf-8"))
    print(d,"stocks",len({r["ts_code"] for r in tl}),"rows",len(tl),"block",len(bt),"block_wan",round(sum(r["amount"] for r in bt)))
