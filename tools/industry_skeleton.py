#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""industry_skeleton.py — B 方案第一步：用脚本生成行业研判「骨架」，避免 LLM 读原始长文。

骨架包含（全部来自结构化数据，无需 LLM）：
    结论 / 结构 / 景气 8 期趋势 / 兄弟行业对比 / 124 行业位次 / 估值口径 /
    成分股 TOP10（含 EBITDA/FCF）/ 产业链 / 量价与供需 / 政策 / 跟踪清单 / 来源表
需要判断的部分留标记 `<!-- LLM: xxx -->`，由第二步的 LLM 只补这几块。

用法:
    python tools/industry_skeleton.py --industry 半导体
    python tools/industry_skeleton.py --industry 水泥 --out raw/daily/_skeleton/水泥.md

输入（只读）:
    07_行业研究/行业深读/{行业}·深读.md             规则底稿（8 期/CR5/成分股）
    raw/companies/{行业}/00_{行业}_产业信息层级.md   量价/供需/政策
    VPS fintech_db.industry_profile                   兄弟行业 + 124 行业位次
    VPS fintech_db（income/cashflow）                 成分股 EBITDA/FCF

输出:
    默认 wiki/syntheses/{行业}.md（status: stub，已含表格与占位标记）
    可用 --out 指定到 raw/daily/_skeleton/ 先审阅
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from vps_query import call_tool, load_config  # noqa: E402

DEEP = ROOT / "07_行业研究" / "行业深读"
COMPANIES = ROOT / "raw" / "companies"
L2_JSON = HERE / "config" / "industries_l2.json"


# ---------------- 解析本地 md ----------------

def parse_frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    fm = {}
    if not m:
        return fm
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"')
    return fm


def sections(text: str) -> dict[str, str]:
    """按 `## ` 切分小节，返回 {标题: 内容}。"""
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if cur:
                out[cur] = "\n".join(buf).strip()
            cur, buf = line[3:].strip(), []
        elif cur:
            buf.append(line)
    if cur:
        out[cur] = "\n".join(buf).strip()
    return out


def pick_table(text: str) -> str:
    """取小节里的第一张 markdown 表（含表头与分隔行）。"""
    lines, table = text.splitlines(), []
    for ln in lines:
        if ln.strip().startswith("|"):
            table.append(ln.rstrip())
        elif table:
            break
    return "\n".join(table)


def read_deep(industry: str) -> tuple[dict, dict]:
    p = DEEP / f"{industry}·深读.md"
    if not p.is_file():
        raise SystemExit(f"缺行业深读：{p}")
    text = p.read_text(encoding="utf-8")
    return parse_frontmatter(text), sections(text)


def read_industry_page(industry: str) -> dict:
    p = COMPANIES / industry / f"00_{industry}_产业信息层级.md"
    if not p.is_file():
        return {}
    return sections(p.read_text(encoding="utf-8"))


# ---------------- VPS 取数 ----------------

def q(cfg, sql: str) -> list[dict]:
    d = call_tool(cfg, "query_sql", {"sql": sql})
    return [dict(zip(d["columns"], r)) for r in d["rows"]]


def brothers(cfg, industry: str, l1: str, period: str) -> list[dict]:
    members = [x["name"] for x in json.loads(L2_JSON.read_text(encoding="utf-8")) if x["l1"] == l1]
    inlist = ",".join("'" + n.replace("'", "''") + "'" for n in members)
    sql = f"""
select industry_name, n_stocks, round((revenue_sum/1e8)::numeric,1) rev_yi,
       round((np_sum/1e8)::numeric,1) np_yi,
       round(revenue_yoy::numeric,4) rev_yoy, round(np_yoy::numeric,4) np_yoy,
       round(gross_margin_med::numeric,4) gm, round(roe_med::numeric,4) roe,
       round(pe_med::numeric,1) pe, round(pb_med::numeric,2) pb
from industry_profile where end_date='{period}' and industry_name in ({inlist})
order by revenue_sum desc"""
    return q(cfg, sql)


def rank(cfg, industry: str, period: str) -> dict:
    sql = f"""
with r as (
  select industry_name, revenue_yoy, pe_med, pb_med,
         row_number() over (order by revenue_yoy desc nulls last) r_rev,
         row_number() over (order by pe_med asc nulls last) r_pe,
         row_number() over (order by pb_med asc nulls last) r_pb,
         count(*) over () n
  from industry_profile where end_date='{period}')
select * from r where industry_name='{industry.replace(chr(39), chr(39)*2)}'"""
    rows = q(cfg, sql)
    return rows[0] if rows else {}


def cash_rows(cfg, industry: str, period: str = "20251231") -> list[dict]:
    ind = industry.replace("'", "''")
    sql = f"""
with cq as (
  select i.ts_code, i.revenue, i.n_income_attr_p,
     coalesce(i.ebitda, f.ebitda, i.ebit + coalesce(cf.depr_fa_coga_dpba,0)
              + coalesce(cf.amort_intang_assets,0)+coalesce(cf.lt_amort_deferred_exp,0)) ebitda,
     coalesce(cf.free_cashflow, cf.n_cashflow_act - cf.c_pay_acq_const_fiolta) fcf
  from income_statement i
  left join fina_indicator f on f.ts_code=i.ts_code and f.end_date=i.end_date
  left join cash_flow_statement cf on cf.ts_code=i.ts_code and cf.end_date=i.end_date
  where i.end_date='{period}' and i.revenue is not null
)
select c.ts_code,
       round((c.revenue/1e8)::numeric,1) rev_yi,
       round((c.n_income_attr_p/1e8)::numeric,2) np_yi,
       round((c.ebitda/c.revenue)::numeric,4) ebitda_margin,
       round((c.fcf/1e8)::numeric,2) fcf_yi
from cq c
where c.ts_code in (select m.con_code from sw_member m join sw_industry s
                    on s.index_code=m.index_code where s.level='L2' and s.industry_name='{ind}')
order by c.revenue desc nulls last limit 10"""
    return q(cfg, sql)


def fmt(v, nd=2, pct=False):
    if v is None or v == "" or (isinstance(v, float) and v != v):
        return "—"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pct:
        return f"{f * 100:.1f}%"
    if abs(f) >= 1e8:
        return f"{f/1e8:.2f}亿"
    if abs(f) >= 1e4:
        return f"{f/1e4:.1f}万"
    return f"{f:.{nd}f}"


def render(industry: str, l1: str, fm: dict, sec: dict, page: dict, br: list[dict], rk: dict, cash: list[dict]) -> str:
    period = fm.get("end_date", "")
    y = period[:4]
    n = fm.get("n_stocks", "?")
    L = []
    a = L.append
    a("---")
    a(f"title: {industry}")
    a("type: synthesis")
    a(f"tags: [{industry}, {l1}, 行业研判]")
    a("created: 2026-11-30")
    a("updated: 2026-11-30")
    a(f'sources: ["[[2026-11-29-{industry}·产业信息层级]]"]')
    a("status: stub")
    a("---")
    a("")
    a(f"# {industry}")
    a("")
    a(f"> 申万二级（一级：{l1}）｜成分股 {n} 家｜财务口径 **{period}**，现金流 **2025 年报**，行情 **2026-11-27**。")
    a("> 本页 80% 由脚本按结构化数据生成，判断部分由 LLM 补写（见 `<!-- LLM -->` 标记）。不构成投资建议，不写目标价。")
    a("")
    a("## 结论")
    a("")
    a("<!-- LLM-START: 结论 -->")
    a(f"> 待写：3–5 条判断 + 至少 1 条反证。可用素材：营收同比 {fm.get('revenue_yoy')}%、净利同比 {fm.get('np_yoy')}%、毛利率 {fm.get('gross_margin')}%、CR5 {fm.get('cr5')}%、PE {fm.get('pe')}/PB {fm.get('pb')}。")
    a("<!-- LLM-END -->")
    a("")
    a("## 一、行业位置与周期")
    a("")
    a("<!-- LLM-START: 行业位置 -->")
    a("> 待写：在{一级}中的位置、规模、周期属性、本轮所处位置（2–4 句）。".format(一级=l1))
    a("<!-- LLM-END -->")
    a("")
    a("## 二、靠什么赚钱（结构特殊处）")
    a("")
    chain = next((v for k, v in page.items() if "产业链" in k), "")
    track = next((v for k, v in page.items() if "跟踪" in k), "")
    valuation = next((v for k, v in page.items() if "行情与估值" in k or "估值" in k), "")
    qz = next((v for k, v in page.items() if "结论" in k), "")
    if chain:
        a("> 以下为产业信息层级原文的产业链结构（未改写）：")
        a("")
        a(chain)
    else:
        a("> 产业信息层级页未提供产业链结构，待补。")
    a("")
    a("## 三、景气与估值水位")
    a("")
    a(f"### 3.1 纵向：8 期趋势（{period} 口径，含年报/季报，仅看方向）")
    a("")
    t = pick_table(sec.get("📈 景气度趋势（8 期）", "") or sec.get("景气度趋势（8 期）", ""))
    a(t if t else "> 深读页无 8 期趋势表。")
    a("")
    a(f"### 3.2 横向：{l1} 同级（{period}）")
    a("")
    a("| 二级行业 | 家数 | 营收(亿) | 净利(亿) | 营收增速 | 净利增速 | 毛利中位 | ROE中位 | PE中位 | PB中位 |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for b in br:
        a(f"| {b['industry_name']} | {b['n_stocks']} | {fmt(b['rev_yi'],1)} | {fmt(b['np_yi'],1)} | {fmt(b['rev_yoy'],pct=True)} | {fmt(b['np_yoy'],pct=True)} | {fmt(b['gm'],pct=True)} | {fmt(b['roe'],pct=True)} | {fmt(b['pe'],1)} | {fmt(b['pb'])} |")
    a("")
    a("### 3.3 全市场位次（124 个申万二级，同报告期）")
    a("")
    if rk:
        a("| 指标 | 位次 | 说明 |")
        a("|---|---|---|")
        a(f"| 营收增速 {fmt(rk.get('revenue_yoy'),pct=True)} | {rk.get('r_rev')} / {rk.get('n')} | 越小越景气 |")
        a(f"| PE 中位 {fmt(rk.get('pe_med'),1)} | {rk.get('r_pe')} / {rk.get('n')} | 越低越便宜（亏损期失真） |")
        a(f"| PB 中位 {fmt(rk.get('pb_med'))} | {rk.get('r_pb')} / {rk.get('n')} | 越低越便宜 |")
    else:
        a("> 位次数据未取到。")
    a("")
    a("### 3.4 估值口径（并列，不合并）")
    a("")
    a(f"- 深读底稿：PE {fm.get('pe')}、PB {fm.get('pb')}（{period}）")
    if valuation:
        vt = pick_table(valuation)
        if vt:
            a("")
            a("> 产业信息层级原文的行情与估值表（未改写）：")
            a("")
            a(vt)
    a("")
    a("## 四、成员分层")
    a("")
    a("### 4.1 成分股营收 TOP10（含 EBITDA 率 / FCF，2025 年报口径）")
    a("")
    a("| 代码 | 营收(亿) | 归母净利(亿) | EBITDA率 | FCF(亿) |")
    a("|---|---:|---:|---:|---:|")
    for c in cash:
        a(f"| {c['ts_code']} | {fmt(c['rev_yi'],1)} | {fmt(c['np_yi'])} | {fmt(c['ebitda_margin'],pct=True)} | {fmt(c['fcf_yi'])} |")
    if not cash:
        a("| — | — | — | — | — |")
    a("")
    a("<!-- LLM-START: 成员分层 -->")
    a("> 待写：分层轴（环节/盈利/现金流）+ 至少三层 + 分层结论 + 反例。")
    a("<!-- LLM-END -->")
    a("")
    a("## 五、陷阱（按被误读概率排序，每条带反例）")
    a("")
    a("<!-- LLM-START: 陷阱 -->")
    a("> 待写：至少 4 条，每条带反例；可参考上方位次与估值口径冲突。")
    a("<!-- LLM-END -->")
    a("")
    a("## 六、跟踪清单（指标 + 阈值 + 具体公司）")
    a("")
    if track:
        a("> 以下为产业信息层级原文的跟踪清单（未改写），阈值与公司由 LLM 补充：")
        a("")
        a(track)
    a("")
    a("<!-- LLM-START: 跟踪补充 -->")
    a("> 待写：在原文清单基础上补阈值与具体公司（≥5 行）。")
    a("<!-- LLM-END -->")
    a("")
    a("## 七、数据缺口")
    a("")
    a("<!-- LLM-START: 数据缺口 -->")
    a("> 待写：≥3 条；注意标注口径（半年报/年报/行情）。")
    a("<!-- LLM-END -->")
    a("")
    a("## 来源表")
    a("")
    a("| 内容 | 来源 | 日期/期间 |")
    a("|---|---|---|")
    a(f"| 8 期趋势、CR5、成分股清单 | `07_行业研究/行业深读/{industry}·深读.md` | {period} |")
    a(f"| 产业链、量价、供需、政策、跟踪清单 | `raw/companies/{industry}/00_{industry}_产业信息层级.md` | 原文基准 2026-11-27 |")
    a("| 兄弟行业、124 行业位次 | VPS `fintech_db.industry_profile` | " + period + " |")
    a("| 成分股 EBITDA/FCF | VPS `income_statement` / `fina_indicator` / `cash_flow_statement` | 2025 年报 |")
    a("")
    a("> 口径重申：财务为 **" + period + "**；现金流为 **20251231**；行情为 **2026-11-27**，三者不可混比。")
    a("> 本页只做研究归档，不构成投资建议，不写目标价。")
    return "\n".join(L) + "\n"


def render_source(industry: str, l1: str, fm: dict, page: dict) -> str:
    period = fm.get("end_date", "")
    a = []
    a.append("---")
    a.append(f"title: 2026-11-29-{industry}·产业信息层级")
    a.append("type: source")
    a.append(f"tags: [{industry}, 产业链, 量价]")
    a.append("created: 2026-11-30")
    a.append("updated: 2026-11-30")
    a.append(f'sources: ["[[00_{industry}_产业信息层级]]"]')
    a.append("status: active")
    a.append("---")
    a.append("")
    a.append(f"# {industry}·产业信息层级（原文摘要）")
    a.append("")
    a.append(f"> 原文：`raw/companies/{industry}/00_{industry}_产业信息层级.md`（数据基准 2026-11-27）")
    a.append(f"> 一级：{l1}；本页由脚本自动摘录，**不改写原文**，判断见 [[{industry}]]。")
    a.append("")
    # 产业链定位
    pos = next((v for k, v in page.items() if "产业链" in k), "")
    if pos:
        a.append("## 一、产业链定位（原文）")
        a.append("")
        a.append(pos)
        a.append("")
    # 结论/判断
    judge = next((v for k, v in page.items() if "判断" in k or "结论" in k), "")
    if judge:
        a.append("## 二、原文判断")
        a.append("")
        a.append(judge)
        a.append("")
    # 行情估值表
    val = next((v for k, v in page.items() if "行情与估值" in k or "估值" in k), "")
    if val:
        t = pick_table(val)
        if t:
            a.append("## 三、行情与估值（原文表）")
            a.append("")
            a.append(t)
            a.append("")
    # 跟踪指标
    track = next((v for k, v in page.items() if "跟踪" in k), "")
    if track:
        a.append("## 四、核心跟踪指标（原文）")
        a.append("")
        a.append(track)
        a.append("")
    # 口径限制
    lim = next((v for k, v in page.items() if "口径" in k or "限制" in k), "")
    if lim:
        a.append("## 五、口径与限制（原文）")
        a.append("")
        a.append(lim)
        a.append("")
    a.append("## 数据缺口")
    a.append("")
    a.append("- 本页只摘录原文，不含 LLM 判断；量价序列的完整性以原文「口径与限制」为准。")
    a.append("- 原文数据基准 2026-11-27，与财务口径（20260630）、现金流口径（20251231）不可混比。")
    a.append("")
    return "\n".join(a)


def main() -> int:
    ap = argparse.ArgumentParser(description="B 方案第一步：生成行业研判骨架")
    ap.add_argument("--industry", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-source", action="store_true", help="不生成 wiki/sources 摘要页")
    args = ap.parse_args()

    l1map = {x["name"]: x["l1"] for x in json.loads(L2_JSON.read_text(encoding="utf-8"))}
    industry = args.industry
    if industry not in l1map:
        raise SystemExit(f"未知行业（不在 124 个申万二级清单里）：{industry}")
    l1 = l1map[industry]

    fm, sec = read_deep(industry)
    page = read_industry_page(industry)
    cfg = load_config()
    period = fm.get("end_date", "")
    br = brothers(cfg, industry, l1, period)
    rk = rank(cfg, industry, period)
    cash = cash_rows(cfg, industry)

    text = render(industry, l1, fm, sec, page, br, rk, cash)
    out = Path(args.out) if args.out else ROOT / "wiki" / "syntheses" / f"{industry}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

    src_path = None
    if not args.no_source:
        src_text = render_source(industry, l1, fm, page)
        src_path = ROOT / "wiki" / "sources" / f"2026-11-29-{industry}·产业信息层级.md"
        src_path.parent.mkdir(parents=True, exist_ok=True)
        src_path.write_text(src_text, encoding="utf-8")

    print(json.dumps({
        "written": str(out), "source": str(src_path) if src_path else None,
        "industry": industry, "l1": l1,
        "chars": len(text), "brothers": len(br), "cash_rows": len(cash),
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
