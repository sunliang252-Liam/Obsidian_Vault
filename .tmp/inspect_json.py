import json,os
p=os.path.join("wiki","_data","2026-12-06_全市场财务评分_2026Q3.json")
d=json.load(open(p,encoding="utf-8"))
print(type(d), list(d.keys())[:12])
def walk(o,path="",depth=0):
    if depth>2: return
    if isinstance(o,dict):
        print("  "*depth, path or "<root>", list(o.keys())[:8])
        for k,v in list(o.items())[:3]:
            walk(v,path+"/"+str(k),depth+1)
    elif isinstance(o,list):
        print("  "*depth, path, "list len", len(o), o[0] if o and not isinstance(o[0],(dict,list)) else (list(o[0].keys())[:8] if o else None))
