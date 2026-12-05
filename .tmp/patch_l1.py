import sys
from pathlib import Path

p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")
a = t.find("def page_l1(")
b = t.find("def page_index(")
assert a != -1 and b != -1

new = '''def page_l1(name: str, ind: dict, subs: list[dict], members: list[dict], rank: int,
            rank_l2: dict, market: dict) -> str:
    is_fin = name in FIN_L1
    L = [
        "---",
        f"title: {name}",
        "type: synthesis",
        f"tags: [{name}, 行业财务, 申万一级]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]", "[[{CONCEPT_PAGE}]]"]',
        "status: active",
        "sw_level: 一级",
        f"n: {ind['n']}",
        f"score_median: {ind['score_median']}",
        f"med_roe: {round(ind['med_roe'], 4) if ind['med_roe'] is not None else ''}",
        f"fcf_margin_agg: {round(ind['fcf_margin_agg'], 6) if ind['fcf_margin_agg'] is not None else ''}",
        "---",
        "",
        f"# {name}（申万一级）",
        "",
        f"> 申万一级（31 个之一）｜下辖 {ind['n_l2']} 个二级、{ind['n']} 家公司｜财务口径 2025 年报（20251231）｜行情 2026-12-04。",
        "> 本页为**财务质量评分数据页**（公司全量明细见各二级行业页），不构成投资建议。",
        "",
        "## 一、一级行业总览",
        "",
    ]
    if is_fin:
        L += [
            f"**一句话**：一级行业评分中位 **{sc(ind['score_median'])}** 分，在 31 个一级行业中排第 **{rank}**；"
            f"营收合计 {yi(ind['sum_revenue'])} 亿元、归母净利合计 {yi(ind['sum_net_profit'])} 亿元、"
            f"ROE 中位 {roe(ind['med_roe'])}、净利率中位 {pct(ind.get('med_net_margin'))}。",
            "",
            "> 一级行业为金融业：源数据 EBITDA 为空、现金流受存贷款扰动，**FCF/OCF/EBITDA 三项口径不适用**，表中留空；"
            "综合评分改用 **ROE 60% + 净利率 40%**（见 [[财务质量综合评分]]）。",
            "",
        ]
    else:
        L += [
            f"**一句话**：一级行业评分中位 **{sc(ind['score_median'])}** 分，在 31 个一级行业中排第 **{rank}**；"
            f"FCF 合计 {yi(ind['sum_fcf'])} 亿元、EBITDA 合计 {yi(ind['sum_ebitda'])} 亿元、"
            f"OCF 合计 {yi(ind['sum_ocf'])} 亿元、ROE 中位 {roe(ind['med_roe'])}。",
            "",
        ]
    L += [metric_table(ind, market, financial=is_fin), ""]
    L += ["## 二、二级行业评分排行", ""]
    if is_fin:
        L += ["| # | 二级行业 | 家数 | 评分中位 | ROE 中位 | 净利率中位 |",
              "|---:|---|---:|---:|---:|---:|"]
        for i, s in enumerate(subs, 1):
            L.append(f"| {i} | {link_l2(s['name'])} | {s['n']} | {sc(s['score_median'])} | "
                     f"{roe(s['med_roe'])} | {pct(s.get('med_net_margin'))} |")
    else:
        L += ["| # | 二级行业 | 家数 | 评分中位 | ROE 中位 | EBITDA(亿) | FCF(亿) | OCF(亿) | FCF率 |",
              "|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
        for i, s in enumerate(subs, 1):
            L.append(f"| {i} | {link_l2(s['name'])} | {s['n']} | {sc(s['score_median'])} | {roe(s['med_roe'])} | "
                     f"{yi(s['sum_ebitda'])} | {yi(s['sum_fcf'])} | {yi(s['sum_ocf'])} | {pct(s['fcf_margin_agg'])} |")
    L += [
        "",
        "## 三、一级内公司评分 TOP 30（全量见二级行业页）",
        "",
        company_table(members, limit=30, financial=is_fin),
        "",
        "## 四、口径与数据缺口",
        "",
        "- 金额为人民币亿元；2025 年报口径，不与季报/半年报混比。",
        "- 一级行业汇总为下辖二级成分股去重后加总；跨二级重复归属极少数，按首个二级计。",
        "- 综合评分为全市场相对分位（0–100），不是预期收益。",
    ]
    if is_fin:
        L.append("- 金融口径评分只含 ROE 与净利率两项，不可与一般行业的评分直接比高低。")
    L += [
        gap_line(members),
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        f"| 逐公司 EBITDA / FCF / OCF / ROE 与综合评分 | `wiki/_data/2026-12-05_全市场财务评分_FY2025.csv`（VPS fintech_db） | 财务 20251231 |",
        f"| 行业汇总与分位排名 | `wiki/_data/2026-12-05_全市场财务评分_FY2025.json` | 生成 {TODAY} |",
        "",
    ]
    return "\\n".join(L)


'''

p.write_text(t[:a] + new + t[b:], encoding="utf-8")
print("patched page_l1")
