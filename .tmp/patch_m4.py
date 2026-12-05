# -*- coding: utf-8 -*-
"""补丁：支持「最新报告期」口径——当 EBITDA 覆盖不足时，第 4 项自动降级为 EBIT。"""
from pathlib import Path

p = Path("tools/industry_score.py")
t = p.read_text(encoding="utf-8")

# 1) row 增加 ebit / ebit_margin
old = '''            "ebitda": ebitda,
            "fcf": fcf,'''
new = '''            "ebitda": ebitda,
            "ebit": ebit,
            "fcf": fcf,'''
assert old in t
t = t.replace(old, new, 1)

old = '''            "net_margin": div(net_profit, revenue) if revenue and revenue > 0 else None,'''
new = '''            "net_margin": div(net_profit, revenue) if revenue and revenue > 0 else None,
            "ebit_margin": div(ebit, revenue) if revenue and revenue > 0 else None,'''
assert old in t
t = t.replace(old, new, 1)

# 2) 决定第 4 项：EBITDA 覆盖率不足 50% 时降级为 EBIT，并补 m4 字段
old = '''    # —— 分位池：营收 > 0 且该指标有效
    valid = [r for r in rows if r["revenue"] is not None and r["revenue"] > 0]'''
new = '''    # —— 第 4 项：年报口径用 EBITDA；季报口径 D&A 未入库时降级用 EBIT
    n_ebitda = sum(1 for r in rows if r["ebitda"] is not None)
    m4_name = "EBITDA" if n_ebitda / max(len(rows), 1) >= 0.5 else "EBIT"
    for r in rows:
        m4 = r["ebitda"] if m4_name == "EBITDA" else r["ebit"]
        if r["revenue"] and r["revenue"] > 0:
            r["m4"] = m4
            r["m4_margin"] = div(m4, r["revenue"])
        else:
            r["m4"] = m4
            r["m4_margin"] = None
        r["m4_source"] = ("income.ebitda" if r["ebitda"] is not None)
        if m4_name == "EBIT":
            r["m4_source"] = "ebit（季报 D&A 未入库，替代 EBITDA）"

    # —— 分位池：营收 > 0 且该指标有效
    valid = [r for r in rows if r["revenue"] is not None and r["revenue"] > 0]'''
assert old in t
t = t.replace(old, new, 1)

# 3) 分位池与评分改用 m4_margin
old = '''    for key in ("roe", "npta", "net_margin", "ocf_margin", "fcf_margin", "ebitda_margin"):'''
new = '''    for key in ("roe", "npta", "net_margin", "ocf_margin", "fcf_margin", "m4_margin"):'''
assert old in t
t = t.replace(old, new, 1)

old = '''            score = (0.30 * p["roe"] + 0.25 * p["ocf_margin"]
                     + 0.25 * p["fcf_margin"] + 0.20 * p["ebitda_margin"])
            basis = "标准口径"
            parts = {"roe": round(p["roe"], 2), "ocf": round(p["ocf_margin"], 2),
                     "fcf": round(p["fcf_margin"], 2), "ebitda": round(p["ebitda_margin"], 2)}'''
new = '''            score = (0.30 * p["roe"] + 0.25 * p["ocf_margin"]
                     + 0.25 * p["fcf_margin"] + 0.20 * p["m4_margin"])
            basis = "标准口径"
            parts = {"roe": round(p["roe"], 2), "ocf": round(p["ocf_margin"], 2),
                     "fcf": round(p["fcf_margin"], 2), "m4": round(p["m4_margin"], 2)}'''
assert old in t
t = t.replace(old, new, 1)

# 4) _agg 增加 m4 汇总（m4 用现金口径同一批 rows）
old = '''    eb, fcf, ocf = csum("ebitda"), csum("fcf"), csum("ocf")'''
new = '''    eb, fcf, ocf = csum("ebitda"), csum("fcf"), csum("ocf")
    m4 = csum("m4")'''
assert old in t
t = t.replace(old, new, 1)

old = '''        "sum_ebitda": eb,
        "sum_fcf": fcf,'''
new = '''        "sum_ebitda": eb,
        "sum_m4": m4,
        "sum_fcf": fcf,'''
assert old in t
t = t.replace(old, new, 1)

old = '''        "ebitda_margin_agg": div(eb, cash_rev),'''
new = '''        "ebitda_margin_agg": div(eb, cash_rev),
        "m4_margin_agg": div(m4, cash_rev),'''
assert old in t
t = t.replace(old, new, 1)

old = '''        "med_ebitda_margin": med("ebitda_margin", cash),'''
new = '''        "med_ebitda_margin": med("ebitda_margin", cash),
        "med_m4_margin": med("m4_margin", cash),'''
assert old in t
t = t.replace(old, new, 1)

# 5) meta 增加 m4_name / metric_mode
old = '''            "score_version": "v3-20261205-npta",'''
new = '''            "score_version": "v4-20261206-m4",
            "m4_name": m4_name,'''
assert old in t
t = t.replace(old, new, 1)

# 6) CSV 增加字段
old = '''    "revenue", "net_profit", "ebitda", "fcf", "ocf", "capex", "roe",'''
new = '''    "revenue", "net_profit", "ebitda", "ebit", "m4", "fcf", "ocf", "capex", "roe",'''
assert old in t
t = t.replace(old, new, 1)

p.write_text(t, encoding="utf-8")
print("scorer patched for m4/EBIT fallback")
