# -*- coding: utf-8 -*-
"""一次性补丁：把金融口径从「净利率」改为「总资产净利率 npta」。"""
from pathlib import Path

p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")

pairs = [
    ('("净利率 中位", pct(ind.get("med_net_margin")), pct(market.get("med_net_margin")))',
     '("ROA 中位（总资产净利率）", pct(ind.get("med_npta")), pct(market.get("med_npta")))'),
    ('L = ["| # | 公司 | ROE | 净利率 | 综合评分 |", "|---:|---|---:|---:|---:|"]',
     'L = ["| # | 公司 | ROE | 总资产净利率 | 综合评分 |", "|---:|---|---:|---:|---:|"]'),
    ('''L.append(f"| {i} | {link_company(c)} | {roe(c['roe'])} | {pct(c['net_margin'])} | {sc(c['score'])} |")''',
     '''L.append(f"| {i} | {link_company(c)} | {roe(c['roe'])} | {pct(c['npta'])} | {sc(c['score'])} |")'''),
    ('综合评分改用 **ROE 55% + EBITDA率 45%**', '综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**'),
    ('综合评分改用 **ROE 60% + 净利率 40%**', '综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**'),
    ('''f"ROE 中位 **{roe(ind['med_roe'])}**、净利率中位 **{pct(ind.get('med_net_margin'))}**；"''',
     '''f"ROE 中位 **{roe(ind['med_roe'])}**、总资产净利率中位 **{pct(ind.get('med_npta'))}**；"'''),
    ('''f"ROE 中位 {roe(ind['med_roe'])}、净利率中位 {pct(ind.get('med_net_margin'))}。"''',
     '''f"ROE 中位 {roe(ind['med_roe'])}、总资产净利率中位 {pct(ind.get('med_npta'))}。"'''),
    ('L += ["| # | 二级行业 | 家数 | 评分中位 | ROE 中位 | 净利率中位 |",',
     'L += ["| # | 二级行业 | 家数 | 评分中位 | ROE 中位 | ROA 中位 |",'),
    ('''f"{roe(s['med_roe'])} | {pct(s.get('med_net_margin'))} |")''',
     '''f"{roe(s['med_roe'])} | {pct(s.get('med_npta'))} |")'''),
    ('`score = 0.60·P(ROE) + 0.40·P(净利率)`', '`score = 0.60·P(ROE) + 0.40·P(总资产净利率 npta)`'),
    ('已改用 ROE+净利率替代，', '已改用 ROE+总资产净利率替代，'),
    ('改用 **ROE 60% + 净利率 40%**，', '改用 **ROE 60% + 总资产净利率（ROA）40%**，'),
    ('- 金融口径评分只含 ROE 与净利率两项，**不可与一般行业的评分直接比高低**。',
     '- 金融口径评分只含 ROE 与总资产净利率（ROA）两项，**不可与一般行业的评分直接比高低**。'),
]

miss = []
for old, new in pairs:
    if old in t:
        t = t.replace(old, new)
    else:
        miss.append(old[:50])

p.write_text(t, encoding="utf-8")
print("patched, miss:", miss)
