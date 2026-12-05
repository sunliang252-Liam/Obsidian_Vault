# -*- coding: utf-8 -*-
"""补丁 4：L1-only 兜底、meta 版本化、金融同池披露、未评分名单、D&A NaN 安全。"""
from pathlib import Path

# ============ industry_score.py ============
p = Path("tools/industry_score.py")
t = p.read_text(encoding="utf-8")

# 1) SQL_MV 带行情日期
old = '''SQL_MV = """
SELECT ts_code, close, pe_ttm, pb, total_mv
FROM stk_daily_basic'''
new = '''SQL_MV = """
SELECT ts_code, close, pe_ttm, pb, total_mv,
       (SELECT max(trade_date)::text FROM stk_daily_basic) AS quote_date
FROM stk_daily_basic'''
assert old in t
t = t.replace(old, new, 1)

# 2) D&A NaN 安全
old = '''           COALESCE(cf.depr_fa_coga_dpba, 0)
             + COALESCE(cf.amort_intang_assets, 0)
             + COALESCE(cf.lt_amort_deferred_exp, 0) AS da'''
new = '''           COALESCE(NULLIF(cf.depr_fa_coga_dpba, 'NaN'::numeric), 0)
             + COALESCE(NULLIF(cf.amort_intang_assets, 'NaN'::numeric), 0)
             + COALESCE(NULLIF(cf.lt_amort_deferred_exp, 'NaN'::numeric), 0) AS da'''
assert old in t
t = t.replace(old, new, 1)

# 3) 追加仅有申万一级的查询
anchor = '''SQL_FIN = """'''
add = '''SQL_SW_L1 = """
SELECT m.con_code AS ts_code,
       l1.industry_name AS l1,
       l1.industry_code AS l1_code
FROM sw_member m
JOIN sw_industry l1 ON l1.index_code = m.index_code AND l1.level = 'L1'
WHERE (m.out_date IS NULL OR m.out_date = '') AND {where}
ORDER BY m.con_code LIMIT {limit}
"""

'''
assert anchor in t
t = t.replace(anchor, add + anchor, 1)

# 4) fetch_all 增加 sw_l1
old = '''    print("[3/6] 财务三表 FY2025 ...", file=sys.stderr)'''
new = '''    print("[2b/6] 仅有申万一级的公司 ...", file=sys.stderr)
    sw_l1 = fetch_paged(cfg, SQL_SW_L1, keyexpr="m.con_code")
    time.sleep(SLEEP)

    print("[3/6] 财务三表 FY2025 ...", file=sys.stderr)'''
assert old in t
t = t.replace(old, new, 1)

old = '''    return {"universe": universe, "sw": sw, "fin": fin, "mv": mv, "idx": idx, "sw_list": sw_list}'''
new = '''    return {"universe": universe, "sw": sw, "sw_l1": sw_l1, "fin": fin, "mv": mv,
            "idx": idx, "sw_list": sw_list}'''
assert old in t
t = t.replace(old, new, 1)

# 5) build_companies：L1-only 兜底
old = '''    fin = {r["ts_code"]: r for r in fetch["fin"]}'''
new = '''    l1_only = {r["ts_code"]: r for r in fetch.get("sw_l1", [])}
    fin = {r["ts_code"]: r for r in fetch["fin"]}'''
assert old in t
t = t.replace(old, new, 1)

old = '''        s = sw.get(code) or {}'''
new = '''        s = sw.get(code) or l1_only.get(code) or {}'''
assert old in t
t = t.replace(old, new, 1)

# 6) score_parts 键名统一 npta
old = '''            parts = {"roe": round(p["roe"], 2), "roa": round(p["npta"], 2)}'''
new = '''            parts = {"roe": round(p["roe"], 2), "npta": round(p["npta"], 2)}'''
assert old in t
t = t.replace(old, new, 1)

# 7) meta 版本化
old = '''        "meta": {
            "generated": time.strftime("%Y-%m-%d"),
            "period": args.period,'''
new = '''        "meta": {
            "generated": time.strftime("%Y-%m-%d"),
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "score_version": "v3-20261205-npta",
            "index_snapshot": "index_components 2026-04-30",
            "period": args.period,'''
assert old in t
t = t.replace(old, new, 1)

old = '''            "quote_date": "stk_daily_basic 最新交易日（2026-12-04）",'''
new = '''            "quote_date": next(iter(mv.values()), {}).get("quote_date") or "stk_daily_basic 最新交易日",'''
assert old in t
t = t.replace(old, new, 1)

p.write_text(t, encoding="utf-8")
print("industry_score patched")

# ============ render_score_pages.py ============
p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")

# 8) 金融同池披露（二级页）
old = '''"表中留空；综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**（见 [[财务质量综合评分]]）。\\n")'''
new = '''"表中留空；综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**（见 [[财务质量综合评分]]）。"
                    "两项分位池为**全市场**（含实业，非金融业内部池），金融口径中位通常高于标准口径，"
                    "**不可据此判断金融业更优**。\\n")'''
assert old in t
t = t.replace(old, new, 1)

# 9) 金融同池披露（一级页）
old = '''            "综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**（见 [[财务质量综合评分]]）。",'''
new = '''            "综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**（见 [[财务质量综合评分]]）；"
            "两项分位池为全市场（含实业），金融口径中位通常高于标准口径，**不可据此判断金融业更优**。",'''
assert old in t
t = t.replace(old, new, 1)

# 10) 方法页补分位池说明
old = '''        f"- 缺失处理：某项指标缺失按 **10 分**惩罚；营收缺失或 ≤0 不评分（当前可评分 {len(scored)} / {len(companies)} 家）。",'''
new = '''        f"- 缺失处理：某项指标缺失按 **10 分**惩罚；营收缺失或 ≤0 不评分（当前可评分 {len(scored)} / {len(companies)} 家）。",
        "- **分位池**：所有分位都在全市场同一池内计算（含银行/非银），不是行业内分位；"
        "金融口径因只取 ROE+ROA 两个维度，中位通常高于标准口径，二者不可直接比高低。",'''
assert old in t
t = t.replace(old, new, 1)

# 11) 来源页：未评分名单 + 版本
old = '''        f"- {len(companies) - len(scored)} 家因营收缺失/为负未评分。",'''
new = '''        f"- {len(companies) - len(scored)} 家因营收缺失/为负未评分："
        + "、".join(f"{c['name']}（{c['ts_code'][:6]}）" for c in companies if c["score"] is None) + "。",'''
assert old in t
t = t.replace(old, new, 1)

# 12) 总览页数据缺口补同池披露
old = '''        "- **评分含 10 分缺失惩罚**：单项指标缺失按 10 分计入（底稿保留原始空值），覆盖情况见各页「数据缺口」。",'''
new = '''        "- **评分含 10 分缺失惩罚**：单项指标缺失按 10 分计入（底稿保留原始空值），覆盖情况见各页「数据缺口」。",
        "- **分位池为全市场同池**（含金融业），不是行业内分位；金融口径中位通常高于标准口径，不可直接比高低。",'''
assert old in t
t = t.replace(old, new, 1)

p.write_text(t, encoding="utf-8")
print("renderer patched")
