#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""industry_score.py — 全市场 FY2025 财务质量评分底稿（FCF / EBITDA / OCF / ROE）。

产出两份底稿（供 tools/render_score_pages.py 渲染成 wiki 页面）：
    wiki/_data/2026-12-05_全市场财务评分_FY2025.csv   逐公司明细
    wiki/_data/2026-12-05_全市场财务评分_FY2025.json  逐公司 + 行业/指数汇总

注：raw/ 在本机为只读（AGENTS.md 事实层约定 + ACL 禁写），故底稿落在 wiki/_data/。

取数：VPS 只读 SQL（fintech_db）。口径：
    EBITDA  income_statement.ebitda → fina_indicator.ebitda → ebit + 折旧摊销
    FCF     cash_flow_statement.free_cashflow → 经营现金流 − 购建固定资产等支付的现金
    OCF     cash_flow_statement.n_cashflow_act
    ROE     fina_indicator.roe（2025 年报，非年化处理）
    行情    stk_daily_basic 最新交易日（总市值 / PE_TTM / PB）

评分（0–100，全市场分位）：
    一般行业 score = 30%·P(ROE) + 25%·P(OCF率) + 25%·P(FCF率) + 20%·P(EBITDA率)
    银行/非银 score = 60%·P(ROE) + 40%·P(总资产净利率 npta)（FCF/OCF/EBITDA 口径不适用，源数据 ebitda 为空）
    P = 去极值（1%/99%）后的全市场分位；某项缺失按 10 分惩罚，缺营收不评分。

用法:
    python tools/industry_score.py                # 取数 + 评分 + 写底稿
    python tools/industry_score.py --dry          # 只跑不写文件
    python tools/industry_score.py --period 20251231

红线：只算数、不写结论；不构成投资建议。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from vps_query import call_tool, load_config  # noqa: E402

BATCH = 1000
SLEEP = 2.05  # ro-sql 限流 30 次/分，留余量


def query(cfg: dict, sql: str) -> list[dict]:
    data = call_tool(cfg, "query_sql", {"sql": sql})
    cols = data.get("columns") or []
    return [dict(zip(cols, r)) for r in (data.get("rows") or [])]


def fetch_paged(cfg: dict, body: str, key: str = "ts_code",
                keyexpr: str | None = None) -> list[dict]:
    """body 内用 {where} 与 {limit} 两个占位符做 keyset 分页。"""
    out: list[dict] = []
    last = ""
    while True:
        cond = f"{keyexpr or key} > '{last}'" if last else "TRUE"
        sql = body.format(where=cond, limit=BATCH)
        rows = query(cfg, sql)
        out.extend(rows)
        if len(rows) < BATCH:
            break
        last = rows[-1][key]
        time.sleep(SLEEP)
    return out


def fnum(v):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def div(a, b):
    a, b = fnum(a), fnum(b)
    if a is None or b is None or b == 0:
        return None
    return a / b


# ---------------------------------------------------------------- 取数

SQL_UNIVERSE = """
SELECT ts_code, name, market, industry, list_date
FROM stock_basic
WHERE list_status = 'L' AND {where}
ORDER BY ts_code LIMIT {limit}
"""

SQL_SW = """
SELECT m.con_code AS ts_code,
       l2.industry_code AS l2_code,
       l2.industry_name AS l2,
       l1.industry_code AS l1_code,
       l1.industry_name AS l1
FROM sw_member m
JOIN sw_industry l2 ON l2.index_code = m.index_code AND l2.level = 'L2'
JOIN sw_industry l1 ON l1.industry_code = l2.parent_code AND l1.level = 'L1'
WHERE (m.out_date IS NULL OR m.out_date = '') AND {where}
ORDER BY m.con_code LIMIT {limit}
"""

SQL_SW_L1 = """
SELECT m.con_code AS ts_code,
       l1.industry_name AS l1,
       l1.industry_code AS l1_code
FROM sw_member m
JOIN sw_industry l1 ON l1.index_code = m.index_code AND l1.level = 'L1'
WHERE (m.out_date IS NULL OR m.out_date = '') AND {where}
ORDER BY m.con_code LIMIT {limit}
"""

SQL_FIN = """
WITH base AS (
    SELECT i.ts_code,
           i.revenue,
           i.n_income_attr_p AS net_profit,
           i.ebit,
           i.ebitda AS ebitda_income,
           f.ebitda AS ebitda_fina,
           f.roe,
           f.npta,
           cf.free_cashflow,
           cf.n_cashflow_act,
           cf.c_pay_acq_const_fiolta AS capex,
           COALESCE(NULLIF(cf.depr_fa_coga_dpba, 'NaN'::numeric), 0)
             + COALESCE(NULLIF(cf.amort_intang_assets, 'NaN'::numeric), 0)
             + COALESCE(NULLIF(cf.lt_amort_deferred_exp, 'NaN'::numeric), 0) AS da
    FROM income_statement i
    LEFT JOIN fina_indicator f
           ON f.ts_code = i.ts_code AND f.end_date = i.end_date
    LEFT JOIN cash_flow_statement cf
           ON cf.ts_code = i.ts_code AND cf.end_date = i.end_date
    WHERE i.end_date = '{period}' AND i.report_type = '1' AND {where}
)
SELECT * FROM base ORDER BY ts_code LIMIT {limit}
"""

SQL_MV = """
SELECT ts_code, close, pe_ttm, pb, total_mv,
       (SELECT max(trade_date)::text FROM stk_daily_basic) AS quote_date
FROM stk_daily_basic
WHERE trade_date = (SELECT max(trade_date) FROM stk_daily_basic) AND {where}
ORDER BY ts_code LIMIT {limit}
"""

SQL_INDEX = """
SELECT index_code, ts_code, weight
FROM index_components
WHERE index_code = '{code}' AND {where}
ORDER BY ts_code LIMIT {limit}
"""

SQL_SW_LIST = """
SELECT index_code, industry_code, industry_name, level, parent_code
FROM sw_industry ORDER BY level, industry_code
"""


def fetch_static(cfg: dict) -> dict:
    """跨年不变的数据：股票池、申万分类、行情、指数成分、行业表。"""
    print("[1/6] 股票池 stock_basic ...", file=sys.stderr)
    universe = fetch_paged(cfg, SQL_UNIVERSE)
    time.sleep(SLEEP)
    print(f"    {len(universe)} 家上市", file=sys.stderr)

    print("[2/6] 申万分类 sw_member ...", file=sys.stderr)
    sw = fetch_paged(cfg, SQL_SW, keyexpr="m.con_code")
    time.sleep(SLEEP)

    print("[2b/6] 仅有申万一级的公司 ...", file=sys.stderr)
    sw_l1 = fetch_paged(cfg, SQL_SW_L1, keyexpr="m.con_code")
    time.sleep(SLEEP)

    print("[4/6] 行情 stk_daily_basic ...", file=sys.stderr)
    mv = fetch_paged(cfg, SQL_MV)
    time.sleep(SLEEP)

    print("[5/6] 指数成分 index_components ...", file=sys.stderr)
    idx = {}
    for code, label in (("000300.SH", "HS300"), ("000905.SH", "ZZ500"),
                        ("000852.SH", "ZZ1000")):
        rows = fetch_paged(cfg, SQL_INDEX.format(code=code, where="{where}", limit="{limit}"))
        idx[label] = {r["ts_code"] for r in rows}
        time.sleep(SLEEP)
        print(f"    {label}: {len(idx[label])}", file=sys.stderr)

    print("[6/6] 申万行业表 sw_industry ...", file=sys.stderr)
    sw_list = query(cfg, SQL_SW_LIST)
    return {"universe": universe, "sw": sw, "sw_l1": sw_l1, "mv": mv,
            "idx": idx, "sw_list": sw_list}


def fetch_fin(cfg: dict, period: str) -> list[dict]:
    print(f"[3/6] 财务三表 {period} ...", file=sys.stderr)
    fin = fetch_paged(cfg, SQL_FIN.format(period=period, where="{where}", limit="{limit}"),
                      keyexpr="i.ts_code")
    time.sleep(SLEEP)
    return fin


def fetch_all(cfg: dict, period: str) -> dict:
    d = fetch_static(cfg)
    d["fin"] = fetch_fin(cfg, period)
    return d


# ---------------------------------------------------------------- 评分

def winsorize(vals: list[float], lo=0.01, hi=0.99) -> list[float]:
    s = sorted(vals)
    n = len(s)
    if n < 5:
        return list(vals)
    a = s[max(0, int(math.floor(lo * (n - 1))))]
    b = s[min(n - 1, int(math.ceil(hi * (n - 1))))]
    return [min(max(v, a), b) for v in vals]


def pct_map(pairs: list[tuple[str, float]]) -> dict[str, float]:
    """pairs: [(code, value)] → code -> 0..100 分位（并列取平均位次）。"""
    items = sorted(pairs, key=lambda x: x[1])
    n = len(items)
    out: dict[str, float] = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][1] == items[i][1]:
            j += 1
        # 同一数值的所有样本取平均位次
        pos = (i + j) / 2.0
        p = 0.0 if n == 1 else pos / (n - 1) * 100.0
        for k in range(i, j + 1):
            out[items[k][0]] = p
        i = j + 1
    return out


FIN_L1 = {"银行", "非银金融"}
M4_NAME = "EBITDA"  # 第4项指标名：年报 EBITDA / 季报 EBIT


def build_companies(fetch: dict, note_map: dict) -> list[dict]:
    uni = {r["ts_code"]: r for r in fetch["universe"]}
    sw = {}
    sw_dupes = 0
    for r in fetch["sw"]:
        if r["ts_code"] in sw:
            sw_dupes += 1
            continue
        sw[r["ts_code"]] = r
    l1_only = {r["ts_code"]: r for r in fetch.get("sw_l1", [])}
    fin = {r["ts_code"]: r for r in fetch["fin"]}
    mv = {r["ts_code"]: r for r in fetch["mv"]}
    idx = fetch["idx"]

    # —— 中证2000 近似重建：沪深市场剔除三大指数成分后，按总市值取前 2000
    zz2000_candidates = []
    for code, u in uni.items():
        if u.get("market") == "北交所":
            continue
        if code in idx["HS300"] or code in idx["ZZ500"] or code in idx["ZZ1000"]:
            continue
        name = (u.get("name") or "")
        if "ST" in name or "退" in name:
            continue
        m = fnum((mv.get(code) or {}).get("total_mv"))
        if m is None:
            continue
        zz2000_candidates.append((code, m))
    zz2000_candidates.sort(key=lambda x: -x[1])
    zz2000 = {c for c, _ in zz2000_candidates[:2000]}

    rows: list[dict] = []
    for code, u in uni.items():
        f = fin.get(code) or {}
        m = mv.get(code) or {}
        s = sw.get(code) or l1_only.get(code) or {}
        revenue = fnum(f.get("revenue"))
        net_profit = fnum(f.get("net_profit"))
        ebit = fnum(f.get("ebit"))
        ebitda = fnum(f.get("ebitda_income"))
        ebitda_src = "income.ebitda" if ebitda is not None else ""
        if ebitda is None:
            ebitda = fnum(f.get("ebitda_fina"))
            if ebitda is not None:
                ebitda_src = "fina.ebitda"
        if ebitda is None and ebit is not None:
            ebitda = ebit + (fnum(f.get("da")) or 0.0)
            ebitda_src = "ebit+DA"
        if ebitda is None:
            ebitda_src = "none"

        fcf = fnum(f.get("free_cashflow"))
        fcf_src = "cashflow.free_cashflow" if fcf is not None else ""
        ocf = fnum(f.get("n_cashflow_act"))
        capex = fnum(f.get("capex"))
        if fcf is None and ocf is not None and capex is not None:
            fcf = ocf - capex
            fcf_src = "ocf-capex"
        if fcf is None:
            fcf_src = "none"

        roe = fnum(f.get("roe"))
        row = {
            "ts_code": code,
            "name": u.get("name") or "",
            "market": u.get("market") or "",
            "list_date": u.get("list_date") or "",
            "l1": s.get("l1") or "",
            "l2": s.get("l2") or "",
            "l1_code": s.get("l1_code") or "",
            "l2_code": s.get("l2_code") or "",
            "note": note_map.get(code) or "",
            "revenue": revenue,
            "net_profit": net_profit,
            "ebitda": ebitda,
            "ebit": ebit,
            "fcf": fcf,
            "ocf": ocf,
            "capex": capex,
            "roe": roe,
            "npta": fnum(f.get("npta")),
            "net_margin": div(net_profit, revenue) if revenue and revenue > 0 else None,
            "ebit_margin": div(ebit, revenue) if revenue and revenue > 0 else None,
            "ebitda_margin": div(ebitda, revenue) if revenue and revenue > 0 else None,
            "fcf_margin": div(fcf, revenue) if revenue and revenue > 0 else None,
            "ocf_margin": div(ocf, revenue) if revenue and revenue > 0 else None,
            "ocf_to_ni": div(ocf, net_profit),
            "ebitda_src": ebitda_src,
            "fcf_src": fcf_src,
            "total_mv": fnum(m.get("total_mv")),
            "pe_ttm": fnum(m.get("pe_ttm")),
            "pb": fnum(m.get("pb")),
            "cash_applicable": (s.get("l1") not in FIN_L1),
            "hs300": code in idx["HS300"],
            "zz500": code in idx["ZZ500"],
            "zz1000": code in idx["ZZ1000"],
            "zz2000": code in zz2000,
        }
        rows.append(row)

    # —— 第 4 项：年报口径用 EBITDA；季报口径 D&A 未入库时降级用 EBIT
    n_ebitda = sum(1 for r in rows if r["ebitda"] is not None)
    global M4_NAME
    m4_name = "EBITDA" if n_ebitda / max(len(rows), 1) >= 0.5 else "EBIT"
    M4_NAME = m4_name
    for r in rows:
        m4 = r["ebitda"] if m4_name == "EBITDA" else r["ebit"]
        if r["revenue"] and r["revenue"] > 0:
            r["m4"] = m4
            r["m4_margin"] = div(m4, r["revenue"])
        else:
            r["m4"] = m4
            r["m4_margin"] = None
        r["m4_source"] = "income.ebitda" if r["ebitda"] is not None else "ebit"
        if m4_name == "EBIT":
            r["m4_source"] = "ebit（季报 D&A 未入库，替代 EBITDA）"

    # —— 分位池：营收 > 0 且该指标有效
    valid = [r for r in rows if r["revenue"] is not None and r["revenue"] > 0]

    pools = {}
    for key in ("roe", "npta", "net_margin", "ocf_margin", "fcf_margin", "m4_margin"):
        pairs = [(r["ts_code"], r[key]) for r in valid if r[key] is not None]
        vals = winsorize([v for _, v in pairs])
        pools[key] = pct_map([(c, v) for (c, _), v in zip(pairs, vals)])

    MISS = 10.0
    for r in rows:
        if r["revenue"] is None or r["revenue"] <= 0:
            r["score"] = None
            r["score_basis"] = "缺营收/不适用"
            r["score_parts"] = None
            continue
        code = r["ts_code"]
        p = {k: pools[k].get(code, MISS) for k in pools}
        if r["l1"] in FIN_L1:
            # 金融业 FCF/OCF/EBITDA 口径不适用（源数据 ebitda 为空、现金流被存贷款扰动）
            # 用「ROE + 总资产净利率（npta）」衡量，后者可剔除高杠杆对 ROE 的放大
            score = 0.60 * p["roe"] + 0.40 * p["npta"]
            basis = "金融口径"
            parts = {"roe": round(p["roe"], 2), "npta": round(p["npta"], 2)}
        else:
            score = (0.30 * p["roe"] + 0.25 * p["ocf_margin"]
                     + 0.25 * p["fcf_margin"] + 0.20 * p["m4_margin"])
            basis = "标准口径"
            parts = {"roe": round(p["roe"], 2), "ocf": round(p["ocf_margin"], 2),
                     "fcf": round(p["fcf_margin"], 2), "m4": round(p["m4_margin"], 2)}
        r["score"] = round(score, 1)
        r["score_basis"] = basis
        r["score_parts"] = parts

    _ = sw_dupes  # 极少数公司同时挂两个二级，取第一个
    return rows


def _agg(rows: list[dict]) -> dict:
    n = len(rows)
    scored = [r for r in rows if r["score"] is not None]
    cash = [r for r in rows if r.get("cash_applicable", True)]
    rev = sum(r["revenue"] for r in rows if r["revenue"])
    npf = sum(r["net_profit"] for r in rows if r["net_profit"] is not None)
    cash_rev = sum(r["revenue"] for r in cash if r["revenue"])

    def csum(key):
        vals = [r[key] for r in cash if r[key] is not None]
        return sum(vals) if vals else None

    eb, fcf, ocf = csum("ebitda"), csum("fcf"), csum("ocf")
    m4 = csum("m4")

    def med(key, pool=None):
        pool = pool or rows
        v = [r[key] for r in pool if r[key] is not None]
        return statistics.median(v) if v else None

    def med_score():
        v = [r["score"] for r in scored]
        return statistics.median(v) if v else None

    def mean_score():
        v = [r["score"] for r in scored]
        return round(sum(v) / len(v), 1) if v else None

    return {
        "n": n,
        "n_scored": len(scored),
        "n_cash": len(cash),
        "sum_revenue": rev,
        "sum_net_profit": npf,
        "sum_ebitda": eb,
        "sum_m4": m4,
        "sum_fcf": fcf,
        "sum_ocf": ocf,
        "fcf_margin_agg": div(fcf, cash_rev),
        "ocf_margin_agg": div(ocf, cash_rev),
        "ebitda_margin_agg": div(eb, cash_rev),
        "m4_margin_agg": div(m4, cash_rev),
        "ocf_to_ni_agg": div(ocf, npf) if npf > 0 else None,
        "med_roe": med("roe"),
        "med_npta": med("npta"),
        "med_net_margin": med("net_margin"),
        "med_fcf_margin": med("fcf_margin", cash),
        "med_ocf_margin": med("ocf_margin", cash),
        "med_ebitda_margin": med("ebitda_margin", cash),
        "med_m4_margin": med("m4_margin", cash),
        "score_median": med_score(),
        "score_mean": mean_score(),
        "n_neg_fcf": sum(1 for r in cash if r["fcf"] is not None and r["fcf"] < 0),
        "n_neg_ocf": sum(1 for r in cash if r["ocf"] is not None and r["ocf"] < 0),
        "n_neg_np": sum(1 for r in rows if r["net_profit"] is not None and r["net_profit"] < 0),
        "cover_ebitda": (sum(1 for r in cash if r["ebitda"] is not None) / len(cash)) if cash else None,
        "cover_fcf": (sum(1 for r in cash if r["fcf"] is not None) / len(cash)) if cash else None,
        "cover_roe": sum(1 for r in rows if r["roe"] is not None) / n if n else None,
    }


def build_industries(rows: list[dict], fetch: dict) -> dict:
    l2_list = [r for r in fetch["sw_list"] if r["level"] == "L2"]
    l1_list = [r for r in fetch["sw_list"] if r["level"] == "L1"]

    by_l2: dict[str, list[dict]] = {}
    by_l1: dict[str, list[dict]] = {}
    for r in rows:
        if r["l1"]:
            by_l1.setdefault(r["l1"], []).append(r)
        if r["l2"]:
            by_l2.setdefault(r["l2"], []).append(r)

    l2_out = []
    for ind in l2_list:
        name = ind["industry_name"]
        members = by_l2.get(name, [])
        if not members:
            continue
        agg = _agg(members)
        agg.update({"name": name, "code": ind["industry_code"],
                    "l1": next((r["l1"] for r in members), ""),
                    "l1_code": ind["parent_code"]})
        l2_out.append(agg)
    l2_out.sort(key=lambda x: -(x["score_median"] if x["score_median"] is not None else -1))

    l1_out = []
    for ind in l1_list:
        name = ind["industry_name"]
        members = by_l1.get(name, [])
        if not members:
            continue
        agg = _agg(members)
        sub = [x for x in l2_out if x["l1"] == name]
        agg.update({"name": name, "code": ind["industry_code"], "n_l2": len(sub)})
        l1_out.append(agg)
    l1_out.sort(key=lambda x: -(x["score_median"] if x["score_median"] is not None else -1))

    unclassified = [r for r in rows if not r["l1"]]
    return {"l2": l2_out, "l1": l1_out, "unclassified": _agg(unclassified) if unclassified else None}


def build_indices(rows: list[dict]) -> dict:
    out = {}
    for key, label in (("hs300", "沪深300"), ("zz500", "中证500"),
                       ("zz1000", "中证1000"), ("zz2000", "中证2000")):
        members = [r for r in rows if r[key]]
        agg = _agg(members)
        agg["label"] = label
        if key == "zz2000":
            new26 = [r for r in members if (r.get("list_date") or "").startswith("2026")]
            agg["n_new2026"] = len(new26)
            agg["mv_new2026"] = sum(r["total_mv"] for r in new26 if r["total_mv"])
            agg["mv_total"] = sum(r["total_mv"] for r in members if r["total_mv"])
            agg["min_mv"] = min((r["total_mv"] for r in members if r["total_mv"]), default=None)
            pool = [r for r in rows if r["market"] != "北交所" and r["total_mv"]
                    and "ST" not in (r["name"] or "") and "退" not in (r["name"] or "")
                    and not (r["hs300"] or r["zz500"] or r["zz1000"])]
            agg["n_pool"] = len(pool)
        agg["members"] = sorted(
            [r["ts_code"] for r in members],
            key=lambda c: -(next(x["score"] for x in members if x["ts_code"] == c) or -1))
        out[key] = agg
    return out


# ---------------------------------------------------------------- 落盘

CSV_FIELDS = [
    "ts_code", "name", "market", "list_date", "l1", "l2", "note",
    "revenue", "net_profit", "ebitda", "ebit", "m4", "fcf", "ocf", "capex", "roe",
    "net_margin", "npta", "ebitda_margin", "fcf_margin", "ocf_margin", "ocf_to_ni",
    "total_mv", "pe_ttm", "pb",
    "hs300", "zz500", "zz1000", "zz2000", "cash_applicable",
    "ebitda_src", "fcf_src", "score_basis", "score",
]


def note_link_map() -> dict[str, str]:
    """扫描 raw/companies 下公司档案文件名，返回 ts_code -> 文件名stem（用于 [[双链]]）。"""
    out = {}
    base = ROOT / "raw" / "companies"
    if not base.is_dir():
        return out
    for p in base.rglob("*.md"):
        stem = p.stem
        parts = stem.split("_")
        if len(parts) >= 3 and parts[0].isdigit() and len(parts[0]) == 6:
            code, mkt = parts[0], parts[1]
            out[f"{code}.{mkt}"] = stem
            # 北交所档案存在用 _SZ_ 后缀的历史命名，两种后缀都映射到 .BJ
            if code[:2] in ("92", "43", "83", "87"):
                out[f"{code}.BJ"] = stem
                out[f"{code}.SZ"] = stem
    return out


YEAR_PERIODS = {"2023": "20231231", "2024": "20241231", "2025": "20251231"}
DEFAULT_YEARS = "2023,2024,2025"
HISTORY_KEYS = ("revenue", "ebitda", "ebitda_margin", "fcf", "fcf_margin",
                "ocf", "ocf_margin", "roe", "score")


def run_period(cfg: dict, note_map: dict, period: str, static: dict | None = None):
    if static is not None:
        fetch = dict(static)
        fetch["fin"] = fetch_fin(cfg, period)
    else:
        fetch = fetch_all(cfg, period)
    print("[评分] 计算分位与综合评分 ...", file=sys.stderr)
    rows = build_companies(fetch, note_map)
    return fetch, rows


def main() -> int:
    ap = argparse.ArgumentParser(description="全市场财务质量评分底稿（支持多年年报）")
    ap.add_argument("--period", default=None, help="单期模式，如 20251231；与 --years 二选一")
    ap.add_argument("--years", default=DEFAULT_YEARS, help="多年模式：2023,2024,2025")
    ap.add_argument("--dry", action="store_true", help="只跑不写文件")
    ap.add_argument("--csv",
                    default="wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.csv")
    ap.add_argument("--json", dest="json_path",
                    default="wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json")
    args = ap.parse_args()

    cfg = load_config()
    note_map = note_link_map()
    print(f"    公司档案链接映射 {len(note_map)} 条", file=sys.stderr)

    if args.period:
        years = [args.period[:4]]
        fetches = {}
        per_year = {}
        fetch, rows = run_period(cfg, note_map, args.period)
        fetches[years[0]] = fetch
        per_year[years[0]] = rows
        latest_meta_period = args.period
    else:
        years = [y.strip() for y in args.years.split(",") if y.strip()]
        fetches, per_year = {}, {}
        static = fetch_static(cfg)
        for y in years:
            period = YEAR_PERIODS.get(y, f"{y}1231")
            print(f"\n===== {y} 年报（{period}）=====", file=sys.stderr)
            fetch, rows = run_period(cfg, note_map, period, static=static)
            fetches[y] = fetch
            per_year[y] = rows
            scored_y = sum(1 for r in rows if r["score"] is not None)
            print(f"    {y}: 公司 {len(rows)} 家，可评分 {scored_y} 家", file=sys.stderr)
        latest_meta_period = YEAR_PERIODS.get(years[-1], f"{years[-1]}1231")

    latest_year = years[-1]
    rows = per_year[latest_year]
    fetch = fetches[latest_year]
    industries = build_industries(rows, fetch)
    indices = build_indices(rows)

    # 把历年的 EBITDA / FCF / OCF / ROE / 评分挂到最新一年的公司行上
    if len(years) > 1:
        idx_by_year = {y: {r["ts_code"]: r for r in per_year[y]} for y in years}
        for r in rows:
            hist = {}
            for y in years:
                x = idx_by_year[y].get(r["ts_code"])
                if not x:
                    continue
                hist[y] = {k: x.get(k) for k in HISTORY_KEYS}
            r["history"] = hist

    scored = [r for r in rows if r["score"] is not None]
    print(f"\n[完成] 最新年 {latest_year}：公司 {len(rows)} 家，可评分 {len(scored)} 家；"
          f"二级行业 {len(industries['l2'])} 个，一级 {len(industries['l1'])} 个", file=sys.stderr)

    if args.dry:
        print(json.dumps({"sample": rows[:2], "l1_top": industries["l1"][:3]},
                         ensure_ascii=False, indent=1)[:4000])
        return 0

    # CSV：最新年基础列 + 各年 ebitda/fcf/ocf/roe/score
    extra = [f"{k}_{y}" for y in years for k in HISTORY_KEYS]
    csv_fields = CSV_FIELDS + extra
    csv_path = ROOT / args.csv
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=csv_fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            out = dict(r)
            for y in years:
                h = (r.get("history") or {}).get(y, {})
                for k in HISTORY_KEYS:
                    out[f"{k}_{y}"] = h.get(k)
            w.writerow(out)

    json_path = ROOT / args.json_path
    payload = {
        "meta": {
            "generated": time.strftime("%Y-%m-%d"),
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "score_version": "v5-20261206-annual3y",
            "m4_name": M4_NAME,
            "index_snapshot": "index_components 2026-04-30",
            "period": latest_meta_period,
            "years": years,
            "periods": {y: YEAR_PERIODS.get(y, f"{y}1231") for y in years},
            "universe": len(rows),
            "scored": len(scored),
            "quote_date": next(iter(fetch["mv"]), {}).get("quote_date") or "stk_daily_basic 最新交易日",
            "score_formula": "0.30*P(ROE)+0.25*P(OCF率)+0.25*P(FCF率)+0.20*P(EBITDA率)；银行/非银 0.60*P(ROE)+0.40*P(总资产净利率 npta)，现金三项口径不适用",
            "zz2000": "近似重建：沪深市场剔除三大指数成分后按总市值取前 2000（官方成分未入库）",
        },
        "companies": rows,
        "industries": industries,
        "indices": indices,
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"已写入 {csv_path}\n已写入 {json_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
