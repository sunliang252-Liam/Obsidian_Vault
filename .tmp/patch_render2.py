# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")
pairs = [
    ('- 金融口径评分只含 ROE 与净利率两项，不可与一般行业的评分直接比高低。',
     '- 金融口径评分只含 ROE 与总资产净利率（ROA）两项，不可与一般行业的评分直接比高低。'),
    ('已改用 ROE+净利率替代评分，', '已改用 ROE+总资产净利率替代评分，'),
    ('        "med_roe": med("med_roe", l2),',
     '        "med_roe": med("med_roe", l2),\n        "med_npta": med("med_npta", l2),'),
]
miss = []
for old, new in pairs:
    if old in t:
        t = t.replace(old, new)
    else:
        miss.append(old[:40])
p.write_text(t, encoding="utf-8")
print("patched, miss:", miss)
