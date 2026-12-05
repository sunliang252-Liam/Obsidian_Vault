import json,os
d=json.load(open(os.path.join("wiki","_data","2026-12-06_全市场财务评分_2026Q3.json"),encoding="utf-8"))
out=[]
for lvl in ("l2","l1"):
    arr=d["industries"][lvl]
    out.append(f"== {lvl}: {len(arr)}")
    for it in arr:
        out.append(f"  {it['name']} | l1={it.get('l1')} | n={it['n']} | n_scored={it['n_scored']} | score_med={it['score_median']}")
unc=d["industries"]["unclassified"]
out.append("== unclassified: "+json.dumps(unc,ensure_ascii=False)[:500])
open(".tmp/ind_out.txt","w",encoding="utf-8").write("\n".join(out))
print("ok", len(out))
