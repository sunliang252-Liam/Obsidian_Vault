import json,os
d=json.load(open(os.path.join("wiki","_data","2026-12-06_全市场财务评分_2026Q3.json"),encoding="utf-8"))
ind=d["industries"]
print("industries type",type(ind),"len",len(ind))
if isinstance(ind,dict):
    k=list(ind.keys())[:5]; print("keys",k); print(json.dumps(ind[k[0]],ensure_ascii=False)[:800])
else:
    print(json.dumps(ind[0],ensure_ascii=False)[:800])
print("--- meta"); print(json.dumps(d["meta"],ensure_ascii=False)[:600])
