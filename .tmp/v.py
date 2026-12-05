import json,os
D=os.path.join(os.path.expanduser("~"),"Documents","deepseek-harness","default-workspace","reports","ann-daily","data","market","2026-12-05")
tl=json.load(open(os.path.join(D,"top_list.json"),encoding="utf-8"))
ti=json.load(open(os.path.join(D,"top_inst.json"),encoding="utf-8"))
for r in tl:
    if r["ts_code"] in ("603169.SH","688489.SH","000158.SZ","600410.SH"):
        print(r["ts_code"],r["name"],"chg",r["pct_change"],"net_wan",round(r["net_amount"]/1e4),"reason",r["reason"][:24])
print("--- 三未信安 inst rows")
for r in ti:
    if r["ts_code"]=="688489.SH":
        print(r["exalter"][:22], "side",r["side"],"buy",round((r["buy"] or 0)/1e4),"sell",round((r["sell"] or 0)/1e4),"net",round((r["net_buy"] or 0)/1e4))
