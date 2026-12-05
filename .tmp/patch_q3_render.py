# -*- coding: utf-8 -*-
"""补丁 6：切到最新报告期（2026 三季报 / EBIT 替代 EBITDA），并删除一级页生成。"""
from pathlib import Path

p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")

# ---------- 1) 常量：数据文件 / 日期 / 来源页 ----------
t = t.replace('DATA = WIKI / "_data" / "2026-12-05_全市场财务评分_FY2025.json"',
              'DATA = WIKI / "_data" / "2026-12-06_全市场财务评分_2026Q3.json"', 1)
t = t.replace('TODAY = "2026-12-05"', 'TODAY = "2026-12-06"', 1)
t = t.replace('SOURCE_PAGE = "2026-12-05-全市场财务评分底稿"',
              'SOURCE_PAGE = "2026-12-06-全市场财务评分底稿"', 1)
t = t.replace('CONCEPT_PAGE = "财务质量综合评分"',
              'CONCEPT_PAGE = "财务质量综合评分"\nPERIOD_NAME = "2026 三季报"\nPERIOD_DATE = "20260930"\nPERIOD_TAG = "2026Q3"', 1)

# ---------- 2) 期间与指标名的全局替换 ----------
reps = [
    ("2025 年报（20251231）", "2026 三季报（20260930）"),
    ("财务口径 2025 年报", "财务口径 2026 三季报"),
    ("2025 年报口径", "2026 三季报口径"),
    ("2025 年报", "2026 三季报"),
    ("FY2025", "2026Q3"),
    ("财务 20251231", "财务 20260930"),
    ("20251231", "20260930"),
    ("2026-12-05_全市场财务评分底稿", "2026-12-06-全市场财务评分底稿"),
    ("2026-12-05-全市场财务评分底稿", "2026-12-06-全市场财务评分底稿"),
    ("2026-12-05_全市场财务评分_FY2025", "2026-12-06_全市场财务评分_2026Q3"),
    ("2026-12-05", "2026-12-06"),
    # 指标：第四项改为 EBIT（季报 D&A 未入库）
    ("EBITDA(亿)", "EBIT(亿)"),
    ("EBITDA率", "EBIT率"),
    ("EBITDA 率", "EBIT 率"),
    ("EBITDA 合计", "EBIT 合计"),
    ("EBITDA/FCF/OCF", "EBIT/FCF/OCF"),
    ("FCF/EBITDA", "FCF/EBIT"),
    ("| EBITDA |", "| EBIT |"),
    ("EBITDA 与 FCF", "EBIT 与 FCF"),
    ("EBITDA 561.92", "EBIT 561.92"),
    ("EBITDA 363.89", "EBIT 363.89"),
    ("未取到 EBITDA", "未取到 EBIT"),
    ("无 EBITDA：", "无 EBIT："),
    ("源数据 EBITDA 为空", "金融业不适用"),
    ("息税折旧摊销前利润（优先 `income_statement.ebitda`）", "息税前利润（季报口径；年报口径为 EBITDA）"),
    ("EBITDA ÷ 营收", "EBIT ÷ 营收"),
    ("EBITDA 率（经营造血率）", "EBIT 率（经营造血率；年报口径为 EBITDA）"),
    ("本评分对银行改用 ROE+EBITDA 替代", "本评分对银行改用 ROE+总资产净利率替代"),
]
for a, b in reps:
    t = t.replace(a, b)

# ---------- 3) 移除一级页生成，并改 L1 链接为纯文本 ----------
old = '''    # —— 一级行业页（整体覆盖）
    for name in l1_titles:
        ind = l1_by_name[name]
        subs = [x for x in l2 if x["l1"] == name]
        page = page_l1(name, ind, subs, by_l1[name], rank_l1[name], rank_l2, market)
        p1 = IND / name / f"{name}.md"
        p1.parent.mkdir(parents=True, exist_ok=True)
        p1.write_text(page, encoding="utf-8")
'''
assert old in t, "L1 loop not found"
t = t.replace(old, '''    # —— 一级行业页不再单独成页（改为分类树内的纯文本一级分组），已删除旧 31 页
''', 1)

# 树页与总览页中的 L1 链接 -> 纯文本
t = t.replace('L.append(f"| {i} | [[{x[\'name\']}]] | {len(subs)} | {x[\'n\']} | {sc(x[\'score_median\'])} | {names} |")',
              'L.append(f"| {i} | {x[\'name\']} | {len(subs)} | {x[\'n\']} | {sc(x[\'score_median\'])} | {names} |")', 1)
t = t.replace('L.append(f"### {i}. [[{x[\'name\']}]]（{x[\'n\']} 家 / {len(subs)} 个二级）")',
              'L.append(f"### {i}. {x[\'name\']}（{x[\'n\']} 家 / {len(subs)} 个二级）")', 1)
t = t.replace('L.append(f"| {i} | [[{x[\'name\']}]] | {x[\'n_l2\']} | {x[\'n\']} |',
              'L.append(f"| {i} | {x[\'name\']} | {x[\'n_l2\']} | {x[\'n\']} |', 1)
t = t.replace('lines.append(f"- **[[{x[\'name\']}]]**：" + " · ".join(',
              'lines.append(f"- **{x[\'name\']}**：" + " · ".join(', 1)
t = t.replace('lines.append(f"- **[[{x[\'name\']}]]**：无二级类目")',
              'lines.append(f"- **{x[\'name\']}**：无二级类目")', 1)

# L2 父链：不再指向一级页
t = t.replace('f"> 上级类目：[[{ind[\'l1\']}]]（申万一级）｜[[{TREE_PAGE}]]"',
              'f"> 上级类目：{ind[\'l1\']}（申万一级）｜[[{TREE_PAGE}]]"', 1)
t = t.replace('f"> 上级类目：[[{l1}]]（申万一级）｜[[{TREE_PAGE}]]\\n"',
              'f"> 上级类目：{l1}（申万一级）｜[[{TREE_PAGE}]]\\n"', 1)

# 分类树说明：一级不再单独成页
t = t.replace("- 一级页「公司 TOP 30」为节选，公司全量明细见对应二级页；无二级归属的 20 家公司只出现在一级页汇总。",
              "- 一级类目不单独成页：一级汇总（家数/评分中位）在本页表格，公司全量明细见对应二级页；无二级归属的 20 家公司只计入一级汇总。", 1)
t = t.replace("- [[{TREE_PAGE}]] → [[农林牧渔]] …（一级）→ [[种植业]] …（二级）→ 公司财务评分页。",
              "- [[{TREE_PAGE}]] → 农林牧渔 …（一级分组）→ [[种植业]] …（二级页）→ 公司财务评分。", 1)

# ---------- 4) 页面前缀描述：三季报口径说明 ----------
t = t.replace('"> 本页由规则从全市场财务底稿生成，只做数据陈列，不构成投资建议、不写目标价。"',
              '"> 本页由规则从全市场财务底稿生成，只做数据陈列，不构成投资建议、不写目标价。"\n        "> 2026 三季报口径：ROE 为前三季度累计、未年化；EBITDA 因季报 D&A 未入库，第 4 项用 EBIT 率替代。",', 1)

p.write_text(t, encoding="utf-8")
print("renderer patched for Q3/EBIT and L1 removal")
