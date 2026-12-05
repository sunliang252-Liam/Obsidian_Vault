#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_score_pages.py — 把全市场财务评分底稿渲染成 vault 行业页 / 指数库页。

输入：wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json（tools/industry_score.py 产出）
输出：
    wiki/syntheses/{申万二级}.md          124 篇：已有研判页「并入」评分章节，缺失「新建」
    wiki/syntheses/{申万一级}.md           31 篇：一级行业数据页（新建/覆盖）
    wiki/syntheses/{指数}成分股财务评分.md   4 篇：沪深300 / 中证500 / 中证1000 / 中证2000
    wiki/syntheses/全市场财务评分总览.md     1 篇：口径、行业排行、覆盖缺口
    wiki/concepts/财务质量综合评分.md        1 篇：方法页
    wiki/sources/2026-12-06-全市场财务评分底稿.md  1 篇：来源页
    wiki/行业财务评分排行.base               1 个：Obsidian Bases 视图（按评分降序）
    wiki/index.md 追加索引区块（幂等）
    wiki/log.md   追加流水（幂等）

红线：只做数据陈列，不写投资建议、不给目标价；所有金额单位「亿元」= 人民币元/1e8。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI = ROOT / "wiki"
SYN = WIKI / "syntheses"
IND = SYN / "行业"  # 行业页两级目录：行业/{一级}/{二级}.md
CON = WIKI / "concepts"
SRC = WIKI / "sources"
DATA = WIKI / "_data" / "2026-12-06_全市场财务评分_FY2023-2025.json"

TODAY = "2026-12-06"
FIN_L1 = {"银行", "非银金融"}
SOURCE_PAGE = "2026-12-06-全市场财务评分底稿"
CONCEPT_PAGE = "财务质量综合评分"
PERIOD_NAME = "2025 年报"
PERIOD_DATE = "20251231"
PERIOD_TAG = "FY2023-2025"
OVERVIEW_PAGE = "全市场财务评分总览"
TREE_PAGE = "申万行业分类树"

SEC_START = "<!-- score-section:start -->"
SEC_END = "<!-- score-section:end -->"
IDX_START = "<!-- score-index:start -->"
IDX_END = "<!-- score-index:end -->"


# ---------------------------------------------------------------- 格式化

def yi(v, nd=2):
    if v is None:
        return "—"
    return f"{v / 1e8:,.{nd}f}"


def pct(v, nd=1):
    if v is None:
        return "—"
    return f"{v * 100:.{nd}f}%"


def roe(v):
    if v is None:
        return "—"
    return f"{v:.2f}%"


def sc(v):
    if v is None:
        return "—"
    return f"{v:.1f}"


def num(v):
    return "—" if v is None else f"{v:,}"


def link_company(c: dict, with_code: bool = False) -> str:
    name = c["name"]
    if c.get("note"):
        return f"[[{c['note']}\\|{name}]]"
    return f"{name}（无档案）"


def link_l2(name: str) -> str:
    return f"[[{name}]]"


# ---------------------------------------------------------------- 行业/指数表

def metric_table(ind: dict, market: dict, financial: bool = False) -> str:
    if financial:
        rows = [
            ("成分股 / 可评分", f"{ind['n']} / {ind['n_scored']}", "—"),
            ("营收合计（亿元）", yi(ind["sum_revenue"]), "—"),
            ("归母净利合计（亿元）", yi(ind["sum_net_profit"]), "—"),
            ("EBITDA 合计", "—（金融口径不适用）", "—"),
            ("FCF 合计", "—（金融口径不适用）", "—"),
            ("OCF 合计", "—（金融口径不适用）", "—"),
            ("综合评分中位", sc(ind["score_median"]), sc(market["score_median"])),
            ("综合评分均值", sc(ind["score_mean"]), sc(market["score_mean"])),
            ("ROE 中位", roe(ind["med_roe"]), roe(market["med_roe"])),
            ("ROA 中位（总资产净利率）", roe(ind.get("med_npta")), roe(market.get("med_npta"))),
            ("净利为负", f"{ind['n_neg_np']} 家", "—"),
        ]
    else:
        rows = [
            ("成分股 / 可评分", f"{ind['n']} / {ind['n_scored']}", "—"),
            ("营收合计（亿元）", yi(ind["sum_revenue"]), "—"),
            ("归母净利合计（亿元）", yi(ind["sum_net_profit"]), "—"),
            ("EBITDA 合计（亿元）", yi(ind["sum_ebitda"]), "—"),
            ("FCF 合计（亿元）", yi(ind["sum_fcf"]), "—"),
            ("OCF 合计（亿元）", yi(ind["sum_ocf"]), "—"),
            ("综合评分中位", sc(ind["score_median"]), sc(market["score_median"])),
            ("综合评分均值", sc(ind["score_mean"]), sc(market["score_mean"])),
            ("ROE 中位", roe(ind["med_roe"]), roe(market["med_roe"])),
            ("EBITDA 率（合计口径）", pct(ind["ebitda_margin_agg"]), pct(market["ebitda_margin_agg"])),
            ("FCF 率（合计口径）", pct(ind["fcf_margin_agg"]), pct(market["fcf_margin_agg"])),
            ("OCF 率（合计口径）", pct(ind["ocf_margin_agg"]), pct(market["ocf_margin_agg"])),
            ("OCF / 归母净利", "—" if ind["ocf_to_ni_agg"] is None else f"{ind['ocf_to_ni_agg']:.2f}",
             "—" if market["ocf_to_ni_agg"] is None else f"{market['ocf_to_ni_agg']:.2f}"),
            ("FCF 为负 / 净利为负", f"{ind['n_neg_fcf']} / {ind['n_neg_np']}", "—"),
        ]
    L = ["| 指标 | 本行业 | 全市场行业中位 |", "|---|---:|---:|"]
    for a, b, c in rows:
        L.append(f"| {a} | {b} | {c} |")
    return "\n".join(L)


def cash(c, key, fn, *a):
    """金融业现金三项留空（口径不适用）。"""
    if not c.get("cash_applicable", True):
        return "—"
    return fn(c[key], *a) if c[key] is not None else "—"


def company_table(members: list[dict], limit: int | None = None,
                  financial: bool = False) -> str:
    ms = sorted(members, key=lambda c: (-(c["score"] if c["score"] is not None else -1),
                                        -(c["revenue"] or 0)))
    if limit:
        ms = ms[:limit]
    if financial:
        L = ["| # | 公司 | ROE | 总资产净利率 | 综合评分 |", "|---:|---|---:|---:|---:|"]
        for i, c in enumerate(ms, 1):
            L.append(f"| {i} | {link_company(c)} | {roe(c['roe'])} | {roe(c['npta'])} | {sc(c['score'])} |")
        return "\n".join(L)
    L = ["| # | 公司 | ROE | EBITDA(亿) | EBITDA率 | FCF(亿) | FCF率 | OCF(亿) | OCF率 | 综合评分 |",
         "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for i, c in enumerate(ms, 1):
        L.append("| {i} | {nm} | {roe} | {eb} | {ebm} | {fcf} | {fm} | {ocf} | {om} | {score} |".format(
            i=i, nm=link_company(c), roe=roe(c["roe"]),
            eb=cash(c, "ebitda", yi), ebm=cash(c, "ebitda_margin", pct),
            fcf=cash(c, "fcf", yi), fm=cash(c, "fcf_margin", pct),
            ocf=cash(c, "ocf", yi), om=cash(c, "ocf_margin", pct),
            score=sc(c["score"])))
    return "\n".join(L)


def gap_line(members: list[dict]) -> str:
    n = len(members)
    no_eb = [c for c in members if c["ebitda"] is None]
    no_fcf = [c for c in members if c["fcf"] is None]
    no_roe = [c for c in members if c["roe"] is None]
    parts = [f"未取到 EBITDA {len(no_eb)} 家", f"FCF {len(no_fcf)} 家", f"ROE {len(no_roe)} 家"]
    detail = []
    if no_fcf:
        detail.append("无 FCF：" + "、".join(c["name"] for c in no_fcf[:8]) + ("…" if len(no_fcf) > 8 else ""))
    if no_eb:
        detail.append("无 EBITDA：" + "、".join(c["name"] for c in no_eb[:8]) + ("…" if len(no_eb) > 8 else ""))
    if no_roe:
        detail.append("无 ROE：" + "、".join(c["name"] for c in no_roe[:8]) + ("…" if len(no_roe) > 8 else ""))
    s = f"- 共 {n} 家，{('；'.join(parts))}。"
    if detail:
        s += "\n- " + "；".join(detail) + "。"
    return s


# ---------------------------------------------------------------- 底稿装载

def load():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    companies = data["companies"]
    by_l2: dict[str, list[dict]] = {}
    by_l1: dict[str, list[dict]] = {}
    for c in companies:
        if c["l1"]:
            by_l1.setdefault(c["l1"], []).append(c)
        if c["l2"]:
            by_l2.setdefault(c["l2"], []).append(c)
    l2 = data["industries"]["l2"]
    l1 = data["industries"]["l1"]
    l2_by_name = {x["name"]: x for x in l2}
    l1_by_name = {x["name"]: x for x in l1}
    rank_l2 = {x["name"]: i + 1 for i, x in enumerate(l2)}
    rank_l1 = {x["name"]: i + 1 for i, x in enumerate(l1)}

    def med(key, pool):
        import statistics
        v = [x[key] for x in pool if x[key] is not None]
        return statistics.median(v) if v else None

    market = {
        "score_median": med("score_median", l2),
        "score_mean": med("score_mean", l2),
        "med_roe": med("med_roe", l2),
        "med_npta": med("med_npta", l2),
        "ebitda_margin_agg": med("ebitda_margin_agg", l2),
        "fcf_margin_agg": med("fcf_margin_agg", l2),
        "ocf_margin_agg": med("ocf_margin_agg", l2),
        "ocf_to_ni_agg": med("ocf_to_ni_agg", l2),
    }
    return data, companies, by_l2, by_l1, l2, l1, l2_by_name, l1_by_name, rank_l2, rank_l1, market


# ---------------------------------------------------------------- 页面片段

def sec_industry_l2(name: str, ind: dict, members: list[dict], rank: int,
                    market: dict, merged: bool = False) -> str:
    is_fin = ind["l1"] in FIN_L1
    fin_note = ""
    if is_fin:
        fin_note = ("\n> 本行业属金融业：金融业不适用、现金流受存贷款扰动，**FCF/OCF/EBITDA 三项口径不适用**，"
                    "表中留空；综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**（见 [[财务质量综合评分]]）。"
                    "两项分位池为**全市场**（含实业，非金融业内部池），金融口径中位通常高于标准口径，"
                    "**不可据此判断金融业更优**。\n")
    merge_note = ""
    if merged:
        merge_note = ("\n- 本节 FCF 首选 `free_cashflow`、缺失时用 `OCF−资本开支` 补齐；"
                      "若与上方研判段的「未取到 FCF」名单不一致，以本节底稿为准（原研判结论未改写）。\n")
    if is_fin:
        one = (f"**行业速览**：申万二级评分中位 **{sc(ind['score_median'])}** 分，"
               f"在 124 个二级行业中排第 **{rank}**；经营口径不适用（见下），"
               f"ROE 中位 **{roe(ind['med_roe'])}**、总资产净利率中位 **{roe(ind.get('med_npta'))}**；"
               f"营收合计 {yi(ind['sum_revenue'])} 亿元、归母净利合计 {yi(ind['sum_net_profit'])} 亿元。")
    else:
        one = (f"**行业速览**：申万二级评分中位 **{sc(ind['score_median'])}** 分，"
               f"在 124 个二级行业中排第 **{rank}**；FCF 合计 {yi(ind['sum_fcf'])} 亿元、"
               f"EBITDA 合计 {yi(ind['sum_ebitda'])} 亿元、OCF 合计 {yi(ind['sum_ocf'])} 亿元；"
               f"ROE 中位 {roe(ind['med_roe'])}；FCF 为负 {ind['n_neg_fcf']} 家、净利为负 {ind['n_neg_np']} 家。")
    L = [
        SEC_START,
        "## 财务质量评分（2025 年报口径）",
        "",
        f"> 数据：`wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json`（VPS 只读库 fintech_db）｜"
        f"财务口径 2025 年报（20251231）｜行情 2026-12-04｜方法见 [[{CONCEPT_PAGE}]]。"
        f"本页只做数据陈列，不构成投资建议。",
        "",
        ("**口径提示**：本节为 **2025 年报**口径，上方研判段为 **2026 半年报**口径，两者不可混比。"
         "\n" if merged else ""),
        one,
        fin_note,
        "### 行业财务指标",
        "",
        metric_table(ind, market, financial=is_fin),
        "",
        f"### 公司评分排行（{len(members)} 家，按综合评分降序）",
        "",
        company_table(members, financial=is_fin),
        "",
        "### 口径与数据缺口",
        "",
        "- 金额为人民币亿元；比率与中位数均为 2025 年报口径，不与季报/半年报混比。",
        "- 综合评分为**全市场相对分位**（0–100），只用于同口径横向排序，不是预期收益。",
    ]
    if is_fin:
        L.append("- 金融口径评分只含 ROE 与总资产净利率（ROA）两项，**不可与一般行业的评分直接比高低**。")
    L += [
        gap_line(members),
        merge_note,
        "",
        SEC_END,
    ]
    return "\n".join(L)


def page_l2_new(name: str, ind: dict, members: list[dict], rank: int, market: dict) -> str:
    tags = f"[{name}, {ind['l1']}, 行业财务, 申万二级]"
    L = [
        "---",
        f"title: {name}",
        "type: synthesis",
        f"tags: {tags}",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]", "[[{CONCEPT_PAGE}]]"]',
        "status: active",
        "auto_generated: true",
        "sw_level: 二级",
        f"n: {ind['n']}",
        f"score_median: {ind['score_median']}",
        f"med_roe: {round(ind['med_roe'], 4) if ind['med_roe'] is not None else ''}",
        f"fcf_margin_agg: {round(ind['fcf_margin_agg'], 6) if ind['fcf_margin_agg'] is not None else ''}",
        "---",
        "",
        f"# {name}",
        "",
        f"> 上级类目：{ind['l1']}（申万一级）｜[[{TREE_PAGE}]]",
        f"> 申万二级（一级：{ind['l1']}）｜成分股 {ind['n']} 家｜财务口径 2025 年报（20251231）｜"
        f"行情 2026-12-04｜评分中位 {sc(ind['score_median'])}（124 个二级中第 {rank}）。",
        "> 本页由规则从全市场财务底稿生成，只做数据陈列，不构成投资建议、不写目标价。",
        "> 2025 年报口径：ROE 为年度值；EBITDA 缺失时用「EBIT + 折旧摊销」兜底；口径为 2025 年报（截至 20251231）。",
        "",
        sec_industry_l2(name, ind, members, rank, market),
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        f"| 逐公司 EBITDA / FCF / OCF / ROE 与综合评分 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv`（VPS fintech_db：income_statement / cash_flow_statement / fina_indicator） | 财务 20251231 |",
        f"| 行业汇总与分位排名 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json` | 生成 {TODAY} |",
        f"| 总市值 / PE_TTM / PB | `stk_daily_basic`（VPS 只读库） | 行情 2026-12-04 |",
        "",
        "> 口径重申：本页所有财务指标均为 **2025 年报（20251231）**，行情为 2026-12-04；"
        "评分是全市场相对分位，不是目标价或收益预测。",
        "",
    ]
    return "\n".join(L)


def page_l1(name: str, ind: dict, subs: list[dict], members: list[dict], rank: int,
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
        f"> 上级类目：[[{TREE_PAGE}]]｜下辖 {ind['n_l2']} 个二级类目",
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
            f"ROE 中位 {roe(ind['med_roe'])}、总资产净利率中位 {roe(ind.get('med_npta'))}。",
            "",
            "> 一级行业为金融业：金融业不适用、现金流受存贷款扰动，**FCF/OCF/EBITDA 三项口径不适用**，表中留空；"
            "综合评分改用 **ROE 60% + 总资产净利率（ROA）40%**（见 [[财务质量综合评分]]）；"
            "两项分位池为全市场（含实业），金融口径中位通常高于标准口径，**不可据此判断金融业更优**。",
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
        L += ["| # | 二级行业 | 家数 | 评分中位 | ROE 中位 | ROA 中位 |",
              "|---:|---|---:|---:|---:|---:|"]
        for i, s in enumerate(subs, 1):
            L.append(f"| {i} | {link_l2(s['name'])} | {s['n']} | {sc(s['score_median'])} | "
                     f"{roe(s['med_roe'])} | {roe(s.get('med_npta'))} |")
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
        L.append("- 金融口径评分只含 ROE 与总资产净利率（ROA）两项，不可与一般行业的评分直接比高低。")
    L += [
        gap_line(members),
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        f"| 逐公司 EBITDA / FCF / OCF / ROE 与综合评分 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv`（VPS fintech_db） | 财务 20251231 |",
        f"| 行业汇总与分位排名 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json` | 生成 {TODAY} |",
        "",
    ]
    return "\n".join(L)


def zz2000_gap(idx: dict) -> str:
    n_new = idx.get("n_new2026")
    share = (idx.get("mv_new2026") or 0) / idx["mv_total"] * 100 if idx.get("mv_total") else None
    min_mv = (idx.get("min_mv") or 0) / 1e4  # 万元 → 亿元
    return "\n".join([
        "- **成分口径为近似重建，非官方成分**：先剔除沪深300/中证500/中证1000 成分与 ST/退市，"
        f"在剩余候选池（{idx.get('n_pool') or 0:,} 家）中按 2026-12-04 总市值取前 2000；入选边界 ≈ **{min_mv:.2f} 亿元**。",
        f"- **最大偏差来自次新股**：近似库中 {n_new} 家为 2026 年新上市，合计总市值占比约 **{share:.1f}%**"
        "（官方样本空间会剔除上市时间不足的证券），因此本页小盘/新股暴露显著高于官方中证2000。",
        "- 其余偏差：单日总市值 vs 官方调整期日均市值与流动性筛选；ST 仅按简称判断；"
        "成分时点为市值快照日（2026-12-04），无 2026-04-30 之后的官方调样。",
        "- 指数层 EBITDA/FCF/OCF 合计与 ROE 中位为**近似成分的等权汇总**，不可与指数收益或官方指数估值混比。",
    ])


def page_index(label: str, key: str, idx: dict, members: list[dict], note: str) -> str:
    ranked = sorted(members, key=lambda c: (-(c["score"] if c["score"] is not None else -1),
                                            -(c["revenue"] or 0)))
    dist = [0, 0, 0, 0, 0]
    for c in ranked:
        s = c["score"]
        if s is None:
            continue
        if s >= 80:
            dist[0] += 1
        elif s >= 60:
            dist[1] += 1
        elif s >= 40:
            dist[2] += 1
        elif s >= 20:
            dist[3] += 1
        else:
            dist[4] += 1
    L = [
        "---",
        f"title: {label} 成分股财务评分（FY2023-2025）",
        "type: comparison",
        f"tags: [指数库, {label}, 财务评分]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]", "[[{CONCEPT_PAGE}]]"]',
        "status: active",
        f"index_code: {key}",
        f"n: {idx['n']}",
        f"score_median: {idx['score_median']}",
        "---",
        "",
        f"# {label} 成分股财务评分（2025 年报口径）",
        "",
        ("> 成分口径：**近似重建**（沪深市场剔除沪深300/中证500/中证1000 成分与 ST 后，按总市值取前 2000）"
         "｜财务口径 2025 年报（20251231）｜行情 2026-12-04。"
         if label == "中证2000" else
         "> 成分口径：`index_components` 快照（库内最新 2026-04-30）｜财务口径 2025 年报（20251231）｜行情 2026-12-04。"),
        f"> 综合评分定义见 [[{CONCEPT_PAGE}]]；行业全量见 [[{OVERVIEW_PAGE}]]。本页只做数据陈列，不构成投资建议。",
        "",
        "## 一、整体分布",
        "",
        "| 指标 | 数值 |",
        "|---|---:|",
        f"| 成分股 / 可评分 | {idx['n']} / {idx['n_scored']} |",
        f"| 综合评分中位 / 均值 | {sc(idx['score_median'])} / {sc(idx['score_mean'])} |",
        f"| ROE 中位 | {roe(idx['med_roe'])} |",
        f"| EBITDA 合计（亿元） | {yi(idx['sum_ebitda'])} |",
        f"| FCF 合计（亿元） | {yi(idx['sum_fcf'])} |",
        f"| OCF 合计（亿元） | {yi(idx['sum_ocf'])} |",
        f"| FCF 率（合计口径） | {pct(idx['fcf_margin_agg'])} |",
        f"| OCF 率（合计口径） | {pct(idx['ocf_margin_agg'])} |",
        f"| 评分 ≥80 / 60–80 / 40–60 / 20–40 / <20 | {dist[0]} / {dist[1]} / {dist[2]} / {dist[3]} / {dist[4]} |",
        "",
        note,
        "",
        f"## 二、全量排行（{len(members)} 家，按综合评分降序）",
        "",
        "| 排名 | 代码 | 简称 | 申万一级 | 申万二级 | ROE | EBITDA(亿) | FCF(亿) | OCF(亿) | FCF率 | 综合评分 |",
        "|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for i, c in enumerate(ranked, 1):
        L.append(f"| {i} | {c['ts_code'][:6]} | {link_company(c)} | {c['l1'] or '未分类'} | "
                 f"{link_l2(c['l2']) if c['l2'] else '—'} | {roe(c['roe'])} | "
                 f"{cash(c, 'ebitda', yi)} | {cash(c, 'fcf', yi)} | {cash(c, 'ocf', yi)} | "
                 f"{cash(c, 'fcf_margin', pct)} | {sc(c['score'])} |")
    L += [
        "",
        "## 三、口径与数据缺口",
        "",
        "- 综合评分为**全市场相对分位**（0–100），四只指数的评分可直接横向比较；但成分股集合不同，"
        "指数层汇总数不可与行业页混比。",
        "- 表内 **—** 表示口径不适用（银行/非银金融的 FCF/OCF/EBITDA）或数据缺失；"
        "上表指数层 EBITDA/FCF/OCF 合计**不含金融业**，否则会被存贷款现金流放大。",
        (zz2000_gap(idx) if label == "中证2000" else
         "- 成分股为库内 `index_components` 快照（2026-04-30），**非最新官方成分**；此后调入调出未反映。"),
        gap_line(members),
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        (f"| 成分股名单 | 近似重建（沪深剔除三大指数成分+ST 后按总市值取前 2000；库内无 932000 官方成分） | 市值 2026-12-04 |"
         if label == "中证2000" else
         f"| 成分股名单 | `index_components`（VPS 只读库 fintech_db） | 2026-04-30 快照 |"),
        f"| 逐公司 EBITDA / FCF / OCF / ROE 与综合评分 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv` | 财务 20251231 |",
        "",
    ]
    return "\n".join(L)


# ---------------------------------------------------------------- frontmatter 工具

def set_fm_props(text: str, props: dict, add_tag: str | None) -> str:
    m = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return text
    meta = m.group(1)
    # 旧底稿页 -> 新底稿页（frontmatter sources 升级）
    meta = meta.replace("2026-12-05-全市场财务评分底稿", "2026-12-06-全市场财务评分底稿")
    lines = meta.splitlines()
    # 更新 updated
    out = []
    for ln in lines:
        if re.match(r"^updated\s*:", ln):
            out.append(f"updated: {props.get('updated', TODAY)}")
        else:
            out.append(ln)
    if not any(re.match(r"^updated\s*:", x) for x in out):
        out.append(f"updated: {TODAY}")
    # tags 追加
    if add_tag:
        for i, ln in enumerate(out):
            mt = re.match(r"^tags\s*:\s*\[(.*)\]\s*$", ln)
            if mt:
                tags = [t.strip() for t in mt.group(1).split(",") if t.strip()]
                if add_tag not in tags:
                    tags.append(add_tag)
                out[i] = "tags: [" + ", ".join(tags) + "]"
                break
    # 业务属性：先删同名，再追加
    keys = {k for k in props if k != "updated"}
    out = [ln for ln in out if not any(re.match(rf"^{re.escape(k)}\s*:", ln) for k in keys)]
    for k in keys:
        v = props[k]
        if v is None or v == "":
            continue
        out.append(f"{k}: {v}")
    return "---\n" + "\n".join(out) + "\n---\n" + text[m.end():]


_HDR_RE = re.compile(r"评分中位 [\d.]+（124 个二级中第 \d+）")


def _refresh_l2_header(path: Path, ind: dict, rank: int) -> None:
    text = path.read_text(encoding="utf-8")
    new = f"评分中位 {sc(ind['score_median'])}（124 个二级中第 {rank}）"
    if _HDR_RE.search(text):
        text = _HDR_RE.sub(new, text, count=1)
        path.write_text(text, encoding="utf-8")


def ensure_parent_link(path: Path, l1: str) -> None:
    """在页面正文最前面（首个 ## 之前）写入「上级类目」，幂等且会修复旧链接。"""
    text = path.read_text(encoding="utf-8")
    line = f"> 上级类目：{l1}（申万一级）｜[[{TREE_PAGE}]]"
    fixed = text.replace(f"一级：[[{l1}]]", f"一级：{l1}")
    if "上级类目：" in fixed:
        if line not in fixed:
            fixed = re.sub(r"^> 上级类目：.*$", line, fixed, count=1, flags=re.M)
        if fixed != text:
            path.write_text(fixed, encoding="utf-8")
        return
    if fixed != text:
        path.write_text(fixed, encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    m = re.search(r"\n## ", text)
    if m:
        text = text[:m.start()] + "\n" + line + "\n" + text[m.start():]
    else:
        text = text.rstrip() + "\n\n" + line + "\n"
    path.write_text(text, encoding="utf-8")


def merge_into_existing(path: Path, section: str, props: dict) -> None:
    text = path.read_text(encoding="utf-8")
    text = set_fm_props(text, props, add_tag="行业财务")
    # 已有标记区块 -> 替换
    if SEC_START in text and SEC_END in text:
        pre = text.split(SEC_START)[0]
        post = text.split(SEC_END, 1)[1]
        text = pre + section + post
    else:
        # 插到最后一个「来源表/来源」二级标题之前，保持来源表在文末
        m = None
        for m2 in re.finditer(r"^##\s*来源表?\s*$", text, re.M):
            m = m2
        block = section + "\n\n"
        if m:
            text = text[:m.start()] + block + text[m.start():]
        else:
            text = text.rstrip() + "\n\n" + block
    # 历史页里的旧底稿文件名/口径一并纠正（页面其余内容不动）
    for a, b in (
        ("2026-12-05_全市场财务评分_FY2025", "2026-12-06_全市场财务评分_FY2023-2025"),
        ("生成 2026-12-05", "生成 2026-12-06"),
        ("2026 三季报（20260930）", "2025 年报（20251231）"),
        ("2026 三季报", "2025 年报"),
        ("2026Q3口径", "2025 年报口径"),
    ):
        text = text.replace(a, b)
    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- 主流程

def main() -> int:
    if not DATA.is_file():
        raise SystemExit(f"底稿不存在：{DATA}，先跑 tools/industry_score.py")

    (data, companies, by_l2, by_l1, l2, l1, l2_by_name, l1_by_name,
     rank_l2, rank_l1, market) = load()
    SYN.mkdir(parents=True, exist_ok=True)
    IND.mkdir(parents=True, exist_ok=True)
    CON.mkdir(parents=True, exist_ok=True)
    SRC.mkdir(parents=True, exist_ok=True)

    # —— 先计算哪些 L2 页已存在（决定并入 or 新建）
    existing = {p.stem: p for p in SYN.rglob("*.md")}
    merged, created = [], []
    l2_titles = [x["name"] for x in l2]
    l1_titles = [x["name"] for x in l1]

    for name in l2_titles:
        ind = l2_by_name[name]
        members = by_l2[name]
        rank = rank_l2[name]
        props = {
            "updated": TODAY, "sw_level": "二级", "n": ind["n"],
            "score_median": ind["score_median"],
            "med_roe": round(ind["med_roe"], 4) if ind["med_roe"] is not None else None,
            "fcf_margin_agg": (round(ind["fcf_margin_agg"], 6)
                               if ind["fcf_margin_agg"] is not None else None),
        }
        path = IND / ind["l1"] / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            auto = "auto_generated: true" in path.read_text(encoding="utf-8")
            section = sec_industry_l2(name, ind, members, rank, market, merged=not auto)
            merge_into_existing(path, section, props)
            _refresh_l2_header(path, ind, rank)
            ensure_parent_link(path, ind["l1"])
            (created if auto else merged).append(name)
        else:
            path.write_text(page_l2_new(name, ind, members, rank, market), encoding="utf-8")
            ensure_parent_link(path, ind["l1"])
            created.append(name)

    # —— 一级行业页不再单独成页（改为分类树内的纯文本一级分组），已删除旧 31 页

    # —— 四个指数库页
    idx_note = {
        "hs300": "> 沪深300 为规模指数，成分以大盘蓝筹为主；评分分布整体偏高属正常，不可据此判断指数未来收益。",
        "zz500": "> 中证500 为中盘指数；评分分布应介于沪深300与中证1000之间，可作横截面参照。",
        "zz1000": "> 中证1000 为小盘指数；小市值公司现金流波动更大，评分离散度通常高于沪深300。",
    }
    zz2000_note = (
        "> **中证2000 成分为近似重建**：库内无 932000.CSI 官方成分，按「沪深市场（剔除北交所）"
        "→剔除沪深300/中证500/中证1000 成分→剔除 ST/退市→按最新总市值取前 2000 名」生成，"
        "**不可等同于官方成分**；偏差见下「口径与数据缺口」。"
    )
    index_meta = {
        "hs300": ("沪深300", "000300.SH"),
        "zz500": ("中证500", "000905.SH"),
        "zz1000": ("中证1000", "000852.SH"),
        "zz2000": ("中证2000", "932000.CSI（近似）"),
    }
    for key, (label, code) in index_meta.items():
        members = [c for c in companies if c[key]]
        note = zz2000_note if label == "中证2000" else idx_note[key]
        page = page_index(label, code, data["indices"][key], members, note)
        (SYN / f"{label}成分股财务评分.md").write_text(page, encoding="utf-8")

    # —— 导航树页（一级→二级）
    write_tree(l1, l2, market)
    # —— 总览页
    write_overview(data, companies, l1, l2, market, by_l2)
    # —— 方法页 / 来源页
    write_concept(companies)
    write_source(companies, data)
    # —— Bases 视图
    write_base()
    # —— index / log
    update_index(l1, l2, companies)
    update_log(l1, l2, companies, len(merged), len(created))

    print(f"二级行业：并入 {len(merged)} 篇，新建 {len(created)} 篇")
    print(f"一级行业：{len(l1)} 篇；指数库：4 篇；总览/方法/来源各 1 篇")
    print(f"并入清单前 10：{merged[:10]}")
    print(f"新建清单前 10：{created[:10]}")
    return 0


# ---------------------------------------------------------------- 其余页面

def write_tree(l1: list[dict], l2: list[dict], market: dict) -> None:
    """申万行业分类树：根页 → 31 个一级 → 124 个二级。只做导航，不含结论。"""
    l2_by_l1: dict[str, list[dict]] = {}
    for x in l2:
        l2_by_l1.setdefault(x["l1"], []).append(x)
    L = [
        "---",
        f"title: {TREE_PAGE}",
        "type: overview",
        "tags: [行业分类, 申万, 导航]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]"]',
        "status: active",
        "---",
        "",
        f"# {TREE_PAGE}（SW2021）",
        "",
        "> **根类目** → 31 个一级类目 → 124 个有成分股的二级类目。",
        f"> 层级：[[{TREE_PAGE}]] → 农林牧渔 …（一级分组）→ [[种植业]] …（二级页）→ 公司财务评分。",
        "> 本页只做导航，不含研判结论；口径见 [[财务质量综合评分]]，全市场排行见 [[全市场财务评分总览]]。",
        "",
        "## 一、一级类目总表（31 个）",
        "",
        "| # | 一级类目 | 二级数 | 家数 | 评分中位 | 二级类目入口 |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for i, x in enumerate(l1, 1):
        subs = l2_by_l1.get(x["name"], [])
        names = " · ".join(f"[[{s['name']}]]" for s in subs)
        L.append(f"| {i} | {x['name']} | {len(subs)} | {x['n']} | {sc(x['score_median'])} | {names} |")
    L += ["", "## 二、分类明细（一级 → 二级）", ""]
    for i, x in enumerate(l1, 1):
        subs = l2_by_l1.get(x["name"], [])
        L.append(f"### {i}. {x['name']}（{x['n']} 家 / {len(subs)} 个二级）")
        L.append("")
        if subs:
            L.append(" · ".join(f"[[{s['name']}]]（{sc(s['score_median'])}）" for s in subs))
        else:
            L.append("- 无二级类目")
        L.append("")
    L += [
        "## 三、说明",
        "",
        "- 一级 / 二级均为**申万 SW2021**；本库数据库与既有目录只有申万分类，无 Wind 11/24 体系映射。",
        "- 有 10 个二级类目无上市成分股（林业Ⅱ、农业综合Ⅱ、其他家电Ⅱ、旅游零售Ⅱ、体育Ⅱ、"
        "本地生活服务Ⅱ、其他银行Ⅱ、社交Ⅱ、油气开采Ⅱ、医疗美容），按规则不建页，故本页只列 124 个。",
        "- 一级类目不单独成页：一级汇总（家数/评分中位）在本页表格，公司全量明细见对应二级页；无二级归属的 20 家公司只计入一级汇总。",
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        "| 行业层级与成分股家数 | `sw_industry` / `sw_member`（VPS fintech_db，SW2021） | 当前有效成分 |",
        "| 评分中位 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json` | 财务 20251231 |",
        "",
    ]
    IND.mkdir(parents=True, exist_ok=True)
    (IND / f"{TREE_PAGE}.md").write_text("\n".join(L), encoding="utf-8")


def write_overview(data, companies, l1, l2, market, by_l2):
    unclassified = data["industries"].get("unclassified")
    scored = [c for c in companies if c["score"] is not None]
    L = [
        "---",
        f"title: {OVERVIEW_PAGE}",
        "type: overview",
        f"tags: [全市场, 财务评分, 行业库, 指数库]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]", "[[{CONCEPT_PAGE}]]"]',
        "status: active",
        "---",
        "",
        f"# {OVERVIEW_PAGE}（2025 年报口径）",
        "",
        "> 2025 年报口径：ROE 为年度值；EBITDA 缺失时用「EBIT + 折旧摊销」兜底；口径为 2025 年报（截至 20251231）。",
        "按申万一级、二级行业与沪深300 / 中证500 / 中证1000 / 中证2000 四个指数库分别成页。",
        "> 行业层级导航见 [[申万行业分类树]]（根 → 31 个一级 → 124 个二级）。",
        "> 方法、权重与局限见 [[财务质量综合评分]]；数据底稿见 [[2026-12-06-全市场财务评分底稿]]。不构成投资建议。",
        "",
        "## 一、覆盖与口径",
        "",
        "| 项 | 数值 |",
        "|---|---:|",
        f"| 上市公司（2025 年报有报表） | {len(companies)} 家 |",
        f"| 可评分（有营收且非不适用） | {len(scored)} 家 |",
        f"| 申万分类覆盖 | {len([c for c in companies if c['l2']])} 家有二级 / {len([c for c in companies if c['l1']])} 家有申万分类 |",
        f"| 未分类（北交所/无申万分类） | {len(companies) - len([c for c in companies if c['l1']])} 家 |",
        "| 财务口径 | 2025 年报（20251231） |",
        "| 行情口径 | 2026-12-04（总市值 / PE_TTM / PB） |",
        "| 一级 / 二级行业 | 31 / 124（有成分股的二级；10 个二级无上市成分已跳过） |",
        "",
        "综合评分（0–100，全市场分位）：**ROE 30% + OCF率 25% + FCF率 25% + EBITDA率 20%**；"
        "银行/非银金融因 FCF/OCF/EBITDA 口径不适用，改用 **ROE 60% + 总资产净利率（ROA）40%**，"
        "其评分不可与一般行业直接比高低。",
        "",
        "> 下表金额列中的 **—** 表示「金融口径不适用」或「数据缺失」；行业层 FCF/OCF/EBITDA 合计不含银行/非银。",
        "",
        "## 二、四大指数库",
        "",
        "| 指数 | 成分/可评分 | 评分中位 | ROE中位 | FCF合计(亿) | OCF合计(亿) | 页面 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for key, label in (("hs300", "沪深300"), ("zz500", "中证500"),
                       ("zz1000", "中证1000"), ("zz2000", "中证2000")):
        x = data["indices"][key]
        L.append(f"| {label} | {x['n']} / {x['n_scored']} | {sc(x['score_median'])} | {roe(x['med_roe'])} | "
                 f"{yi(x['sum_fcf'])} | {yi(x['sum_ocf'])} | [[{label}成分股财务评分]] |")
    L += [
        "",
        "> 中证2000 为**近似重建**（库内无官方成分），明细见该页「口径与数据缺口」。",
        "",
        "## 三、31 个一级行业排行（按评分中位降序）",
        "",
        "| # | 一级行业 | 二级数 | 家数 | 评分中位 | ROE中位 | EBITDA(亿) | FCF(亿) | OCF(亿) | FCF率 |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, x in enumerate(l1, 1):
        L.append(f"| {i} | {x['name']} | {x['n_l2']} | {x['n']} | {sc(x['score_median'])} | {roe(x['med_roe'])} | "
                 f"{yi(x['sum_ebitda'])} | {yi(x['sum_fcf'])} | {yi(x['sum_ocf'])} | {pct(x['fcf_margin_agg'])} |")
    L += [
        "",
        "## 四、124 个二级行业排行（按评分中位降序）",
        "",
        "| # | 二级行业 | 一级 | 家数 | 评分中位 | ROE中位 | FCF(亿) | OCF(亿) | FCF率 |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for i, x in enumerate(l2, 1):
        L.append(f"| {i} | [[{x['name']}]] | {x['l1']} | {x['n']} | {sc(x['score_median'])} | {roe(x['med_roe'])} | "
                 f"{yi(x['sum_fcf'])} | {yi(x['sum_ocf'])} | {pct(x['fcf_margin_agg'])} |")
    L += [
        "",
        "## 五、数据缺口",
        "",
        "- **未分类公司**：北交所 347 家在申万 SW2021 体系内无分类（本库另有 `raw/companies/北交所/` 名录），"
        f"另有个别无申万分类公司，合计 {len(companies) - len([c for c in companies if c['l1']])} 家未进入行业页；"
        f"有申万一级但无二级的 {len([c for c in companies if c['l1'] and not c['l2']])} 家，已计入一级行业汇总、不进二级行业页。",
        "- **10 个二级行业无上市成分股**（体育Ⅱ、其他家电Ⅱ、其他银行Ⅱ、农业综合Ⅱ、医疗美容、旅游零售Ⅱ、"
        "本地生活服务Ⅱ、林业Ⅱ、油气开采Ⅱ、社交Ⅱ），未建页。",
        "- **FCF 口径**：金融（银行/非银）的现金流口径失真，已改用 ROE+总资产净利率替代评分，"
        "现金三项在整个库中留空；地产仍用标准口径，引用时须注明。",
        "- **年报口径**：只用 2025 年报，每年独立评分，不与季报混比。",
        "- **指数成分**：库内成分快照为 2026-04-30，非最新；中证2000 为近似重建。",
        "- **评分含 10 分缺失惩罚**：单项指标缺失按 10 分计入（底稿保留原始空值），覆盖情况见各页「数据缺口」。",
        "- **分位池为全市场同池**（含金融业），不是行业内分位；金融口径中位通常高于标准口径，不可直接比高低。",
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        f"| 全市场逐公司评分底稿 | `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv` / `.json` | 生成 {TODAY} |",
        "| 财务三表 | VPS 只读库 fintech_db：`income_statement` / `cash_flow_statement` / `fina_indicator` | 20251231 |",
        "| 申万分类 | `sw_industry` / `sw_member`（SW2021） | 当前有效成分 |",
        "| 指数成分 | `index_components` | 2026-04-30 |",
        "| 行情 | `stk_daily_basic` | 2026-12-04 |",
        "",
    ]
    (SYN / f"{OVERVIEW_PAGE}.md").write_text("\n".join(L), encoding="utf-8")


def write_concept(companies):
    scored = [c for c in companies if c["score"] is not None]
    L = [
        "---",
        "title: 财务质量综合评分",
        "type: concept",
        f"tags: [财务, 评分方法, FCF, EBITDA, OCF, ROE]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]"]',
        "status: active",
        "---",
        "",
        f"# {CONCEPT_PAGE}",
        "",
        "## 一句话定义",
        "",
        "把每家上市公司的 **ROE（盈利能力）、OCF 率（经营现金流质量）、FCF 率（自由现金流质量）、"
        "EBITDA 率（经营造血率）** 四个指标，在全市场横截面内换成 0–100 分位后加权求和，"
        "得到一个可跨公司、跨行业、跨指数比较的相对评分。",
        "",
        "## 为什么重要",
        "",
        "- 单看 ROE 会奖励高杠杆（银行、地产），单看 FCF 会奖励收缩期的低资本开支，单看绝对值会奖励规模。",
        "- 四项并置，等于同时问四个问题：**赚不赚钱、利润是不是现金、扩产之后还剩多少现金、经营本身造不造血**。",
        "- 评分是**相对分位**，只回答「在全市场里排第几」，不回答「贵不贵」「会不会涨」。",
        "",
        "## 关键要素",
        "",
        "### 取数口径（2025 年报 20251231）",
        "",
        "| 指标 | 字段优先级 | 说明 |",
        "|---|---|---|",
        "| EBITDA | 年报口径 `income_statement.ebitda` → `fina_indicator.ebitda` → `ebit`+折旧摊销 | 年报 EBITDA 覆盖约 99.8%；2023–2025 三年同一口径 |",
        "| FCF | `cash_flow_statement.free_cashflow` → `n_cashflow_act − c_pay_acq_const_fiolta` | 缺失标「不适用」，不补数 |",
        "| OCF | `cash_flow_statement.n_cashflow_act` | 经营活动现金流净额 |",
        "| ROE | `fina_indicator.roe` | 年报口径，三年各自独立计算；不与季报混比 |",
        "| 比率 | 各指标 ÷ 营业收入 | 营收 ≤ 0 不评分 |",
        "",
        "### 评分公式",
        "",
        "- 一般行业：`score = 0.30·P(ROE) + 0.25·P(OCF率) + 0.25·P(FCF率) + 0.20·P(EBITDA率)`",
        "- 银行 / 非银金融：`score = 0.60·P(ROE) + 0.40·P(总资产净利率 npta)`（FCF/OCF/EBITDA 口径不适用："
        "现金流受存贷款扰动，三项一律留空不参与评分）",
        "- `P` = 全市场分位：先对每项做 1%/99% 去极值，再换算为 0–100 分位（并列取平均位次）。",
        f"- 缺失处理：某项指标缺失按 **10 分**惩罚；营收缺失或 ≤0 不评分（当前可评分 {len(scored)} / {len(companies)} 家）。",
        "- **分位池**：所有分位都在全市场同一池内计算（含银行/非银），不是行业内分位；"
        "金融口径因只取 ROE+ROA 两个维度，中位通常高于标准口径，二者不可直接比高低。",
        "",
        "## 怎么读评分表（每列含义）",
        "",
        "| 列 | 单位/口径 | 怎么算 | 怎么读 | 常见误读 |",
        "|---|---|---|---|---|",
        "| ROE | % | 归母净利 ÷ 归母净资产（2025 年报） | 股东资本的回报率；同行业内越高越好 | 高杠杆会放大 ROE（银行/地产），要与总资产净利率并读；负值=亏损 |",
        "| EBITDA(亿) | 亿元 | 息税前利润（三年年报口径） | 经营造血的**绝对规模**（未扣折旧，比净利润更接近现金造血） | 跨行业比规模≠比质量；重资产行业 EBITDA 天然大 |",
        "| EBITDA率 | % | EBITDA ÷ 营收 | 主业赚钱的「毛厚度」 | 行业属性差异极大（白酒 50%+ vs 加工 6%），**只在本行业内比** |",
        "| FCF(亿) | 亿元 | 经营现金流 − 资本开支（优先库表 `free_cashflow`） | 真正可自由支配的钱（分红/还债/回购） | 负值要区分「扩产投入」还是「经营失血」 |",
        "| FCF率 | % | FCF ÷ 营收 | 收入转自由现金的效率 | 营收很小或为负时分母失真；金融业不适用 |",
        "| OCF(亿) | 亿元 | 经营活动现金流净额 | 利润的含金量（应收/存货占款少则高） | 单年 OCF 受票据与回款节奏扰动，最好看 2–3 年 |",
        "| OCF率 | % | OCF ÷ 营收 | 收入的现金回收效率 | 与 FCF率 的差额 ≈ 资本开支强度 |",
        "| 综合评分 | 0–100 | 四项全市场分位加权（口径见上） | 横向排位，不是目标价、不是收益预测 | 金融口径不可与实业直接比；含缺失 10 分惩罚 |",
        "",
        "**读表四步**：",
        "",
        "1. **先看评分**：它在全市场（或本行业）处在什么分位，是排头还是排尾。",
        "2. **再看 ROE 是不是「真回报」**：ROE 与 OCF率/FCF率 是否同向；ROE 高但现金差 = 纸面利润。",
        "3. **看 OCF率 − FCF率 的差**：差大 = 资本开支重（重资产/扩张期）；差小 = 轻资产、现金留存多。",
        "4. **最后看绝对值**：EBITDA/FCF 只有几千万的，比率容易被小分母放大，别当结论。",
        "",
        "**对号入座（示例）**：",
        "",
        "- 80 分以上：ROE 高、OCF率 与 FCF率 同向为正、EBITDA 率不弱，四项齐 —— 典型「高现金转化」。",
        "- 60–80 分：常见「EBITDA 强、OCF 也为正，但 FCF 被资本开支压低」——重资产但现金流仍健康。",
        "- 40–60 分：看 OCF 与 FCF 的差额 —— 差额大说明赚的钱又投回去了，评分被资本开支拉低。",
        "- 40 分以下：EBIT 或 FCF 为负、或某一项缺失被扣 10 分；小公司比率分母小，必须回看绝对值。",
        "",
        "## 与其他概念的关系",
        "",
        "- 与 [[银行股分析框架]]：银行现金流指标失真，本评分对银行改用 ROE+总资产净利率替代，二者结论应互相校验。",
        "- 与行业页：行业页展示行业内公司排行与行业汇总，评分是行业比较的统一尺子。",
        "- 与 `industry_profile` 的 ROE/PE/PB：那是行业指数口径，本评分是公司口径，不可混比。",
        "",
        "## 局限（引用时必须一并说明）",
        "",
        "1. **相对分位随样本变化**：全市场分布一变，历史分数不可直接续用。",
        "2. **周期性行业**：FCF/EBIT 在周期顶部天然好看，评分含景气成分，不等于质地。",
        "3. **金融与地产**：银行/非银的 FCF/OCF/EBITDA 口径失真，已改用 ROE+总资产净利率替代，"
        "其评分**不可与一般行业直接比高低**；地产仍用标准口径，FCF 受预售影响。",
        "4. **缺失惩罚**：10 分惩罚会压低数据不全的公司，需与「未取到」名单并读。",
        "5. **报告期局限**：本页用 2025 年报口径，最新财务期 2025-12-31；三年评分是各自年度的全市场分位，跨年比较要注意分位池每年不同。",
        "",
        "## 开放问题",
        "",
        "- 是否加入 5 年稳定性（ROE 标准差 / FCF 连续为正年数）作为第二维？",
        "- 金融业是否改用「ROE + 不良率 + 拨备覆盖」的行业专用评分？",
        "- 地产是否剔除 FCF 或改用「经营现金流 − 存货增加」口径？",
        "",
        "## 来源",
        "",
        f"- [[{SOURCE_PAGE}]]：全市场评分底稿与取数说明。",
        "",
    ]
    (CON / f"{CONCEPT_PAGE}.md").write_text("\n".join(L), encoding="utf-8")


def write_source(companies, data):
    scored = [c for c in companies if c["score"] is not None]
    L = [
        "---",
        f"title: {SOURCE_PAGE}",
        "type: source",
        f"tags: [财务底稿, 全市场, 评分, VPS]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["VPS fintech_db：income_statement / cash_flow_statement / fina_indicator / sw_industry / sw_member / index_components / stk_daily_basic"]',
        "status: active",
        "---",
        "",
        f"# {SOURCE_PAGE}",
        "",
        "## 来源信息",
        "",
        f"- 生成脚本：`tools/industry_score.py`（取数 + 评分）、`tools/render_score_pages.py`（渲染）",
        "- 取数通道：VPS 只读 SQL（ro-sql MCP）上的 fintech_db，PostgreSQL",
        f"- 生成日期：{TODAY}",
        "- 财务口径：2025 年报（end_date = 20251231，report_type = 1）",
        "- 行情口径：`stk_daily_basic` 最新交易日 2026-12-04",
        "- 底稿路径（**明文文件，非 wiki 页面**）：",
        "  - `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv`（逐公司明细，UTF-8 BOM，Excel 可直接打开）",
        "  - `wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json`（逐公司 + 行业/指数汇总）",
        "",
        "## 核心口径",
        "",
        "| 指标 | 取数优先级 | 覆盖率 |",
        "|---|---|---|",
        f"| EBITDA | income.ebitda → fina.ebitda → ebit+折旧摊销 | {sum(1 for c in companies if c['ebitda'] is not None) / len(companies) * 100:.1f}% |",
        f"| FCF | cashflow.free_cashflow → OCF−capex | {sum(1 for c in companies if c['fcf'] is not None) / len(companies) * 100:.1f}% |",
        f"| OCF | cashflow.n_cashflow_act | {sum(1 for c in companies if c['ocf'] is not None) / len(companies) * 100:.1f}% |",
        f"| ROE | fina_indicator.roe | {sum(1 for c in companies if c['roe'] is not None) / len(companies) * 100:.1f}% |",
        "",
        f"> 注：金融业（银行/非银，`cash_applicable=false`）的现金流受存贷款扰动，"
        f"其现金三项不参与覆盖率与评分；上表覆盖率为全样本口径。",
        "",
        "## 核心数字",
        "",
        f"- 上市公司 {len(companies)} 家，可评分 {len(scored)} 家；",
        f"- 申万一级 {len(data['industries']['l1'])} 个、二级 {len(data['industries']['l2'])} 个（有成分股）；",
        "- 四大指数：沪深300 / 中证500 / 中证1000 / 中证2000（后者近似重建）。",
        "",
        "## 与其他来源的关系",
        "",
        f"- 方法页：[[{CONCEPT_PAGE}]]",
        f"- 总览页：[[{OVERVIEW_PAGE}]]",
        "- 与 `tools/cash_quality.py` 同源（EBIT/EBITDA 与 FCF 取数逻辑一致），但本底稿追加 OCF、ROE 与全市场评分。",
        "",
        "## 我的判断（口径层面，非投资结论）",
        "",
        "- 本底稿适合做**横截面排序**与**行业间现金流质量对照**；不适合做时间序列比较（评分随全市场分布变动）。",
        "- 银行/非银的评分不可与一般行业直接比高低，已在页面标注「金融口径」。",
        "- 中证2000 为近似成分，引用时须保留该限制说明。",
        "",
        "## 数据缺口",
        "",
        f"- {len(companies) - len(scored)} 家因营收缺失/为负未评分："
        + "、".join(f"{c['name']}（{c['ts_code'][:6]}）" for c in companies if c["score"] is None) + "。",
        "- 北交所 347 家无申万分类，未进入行业页；仅有市值与财务底稿。",
        "- 指数成分为 2026-04-30 快照，滞后于当前；中证2000 无官方成分。",
        "- 2026 年报/中报未纳入，评分止于 2025 年报。",
        "",
    ]
    (SRC / f"{SOURCE_PAGE}.md").write_text("\n".join(L), encoding="utf-8")


def write_base():
    content = """filters:
  and:
    - file.hasTag("行业财务")
views:
  - type: table
    name: 行业财务评分排行
    order:
      - file.name
      - sw_level
      - n
      - score_median
      - med_roe
      - fcf_margin_agg
      - updated
    sort:
      - property: score_median
        direction: DESC
  - type: table
    name: 按一级行业
    order:
      - file.name
      - n
      - score_median
      - med_roe
    filters:
      and:
        - sw_level == "一级"
    sort:
      - property: score_median
        direction: DESC
"""
    (WIKI / "行业财务评分排行.base").write_text(content, encoding="utf-8")


def update_index(l1, l2, companies):
    idx = WIKI / "index.md"
    text = idx.read_text(encoding="utf-8")
    l2_by_l1: dict[str, list[dict]] = {}
    for x in l2:
        l2_by_l1.setdefault(x["l1"], []).append(x)
    lines = [
        IDX_START,
        "",
        f"## 行业财务评分库（{TODAY}，2025 年报口径）",
        "",
        f"- [[{TREE_PAGE}]] — **行业层级导航**：根类目 → 31 个一级类目 → 124 个二级类目",
        f"- [[{OVERVIEW_PAGE}]] — 全市场 {len(companies)} 家：口径、31 个一级与 124 个二级行业排行、四大指数速览（{TODAY}）",
        f"- [[{CONCEPT_PAGE}]] — 评分方法：ROE/OCF率/FCF率/EBITDA率 四项加权分位、金融业替代口径与五个局限",
        f"- [[{SOURCE_PAGE}]] — 底稿来源：VPS fintech_db 三表 + 申万分类 + 指数成分，含覆盖率与数据缺口",
        "- [[2026-12-05-全市场财务评分底稿]] — 历史版本：FY2025 年报口径底稿（已被 FY2023-2025 版取代，留档）",
        "",
        "### 指数库",
        "",
        "- [[沪深300成分股财务评分]] — 300 家按综合评分降序全量排行",
        "- [[中证500成分股财务评分]] — 500 家按综合评分降序全量排行",
        "- [[中证1000成分股财务评分]] — 1000 家按综合评分降序全量排行",
        "- [[中证2000成分股财务评分]] — 2000 家按综合评分降序全量排行（成分近似重建，见页内说明）",
        "",
        "### 一级类目（31）→ 二级类目（124，括号内为评分中位）",
        "",
    ]
    for x in l1:
        subs = l2_by_l1.get(x["name"], [])
        if not subs:
            lines.append(f"- **{x['name']}**：无二级类目")
            continue
        lines.append(f"- **{x['name']}**：" + " · ".join(
            f"[[{s['name']}]]（{sc(s['score_median'])}）" for s in subs))
    lines += ["", IDX_END, ""]
    block = "\n".join(lines)
    if IDX_START in text and IDX_END in text:
        pre = text.split(IDX_START)[0]
        post = text.split(IDX_END, 1)[1]
        text = pre + block + post
    else:
        text = text.rstrip() + "\n\n" + block
    idx.write_text(text, encoding="utf-8")


def update_log(l1, l2, companies, n_merged, n_created):
    log = WIKI / "log.md"
    text = log.read_text(encoding="utf-8") if log.exists() else "# 知识演化史\n"
    marker = f"## [{TODAY}] ingest | 全市场财务评分（行业页 + 指数库）"
    if marker in text:
        return
    scored = [c for c in companies if c["score"] is not None]
    entry = f"""
{marker}
- 新增：wiki/syntheses/{'、'.join(x['name'] for x in l2[:5])} 等 {len(l2)} 篇二级行业页（其中新建 {n_created} 篇、并入现有研判页 {n_merged} 篇）
- 新增：wiki/syntheses/ 31 篇一级行业页 + 4 篇指数库页 + 总览页 + concepts/财务质量综合评分 + sources/{SOURCE_PAGE}
- 新增：wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv / .json（{len(companies)} 家，可评分 {len(scored)}）
- 更新：wiki/index.md, wiki/log.md
- 备注：2025 年报口径；FCF/EBIT/OCF/ROE 分位加权评分；中证2000 成分近似重建
"""
    log.write_text(text.rstrip() + "\n" + entry, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
