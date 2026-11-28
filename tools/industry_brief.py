#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""industry_brief.py — 行业汇总快照（引擎④ 的输入）。

数据来源：VPS 只读 SQL 上的 fintech_db：
    industry_profile（行业财务/估值汇总，按报告期）
    sw_industry + sw_member（申万行业与成分股）
    income_statement（成分股营收，用于列行业龙头）

用法:
    python tools/industry_brief.py --industry 白酒Ⅱ
    python tools/industry_brief.py                      # 全部行业，按营收排序
    python tools/industry_brief.py --industry 白酒Ⅱ --out raw/daily/2026-11-29_行业快照_白酒Ⅱ.md

口径: industry_profile 按报告期汇总（年报/半年报/季报），输出必须注明期次，不可跨期混比。
红线: 本工具只出数，不写行业判断；研判写 wiki/syntheses/。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from vps_query import call_tool, load_config  # noqa: E402

SQL_OVERVIEW = HERE / "sql" / "industry_overview.sql"

MEMBERS_SQL = """
WITH m AS (
    SELECT m.con_code
    FROM sw_member m
    JOIN sw_industry s ON s.index_code = m.index_code
    WHERE s.level = 'L2' AND s.industry_name = '{ind}'
)
SELECT i.ts_code, i.revenue, i.n_income_attr_p AS net_profit
FROM income_statement i
JOIN m ON m.con_code = i.ts_code
WHERE i.end_date = '{period}'
ORDER BY i.revenue DESC NULLS LAST
LIMIT 10
"""


def fmt(v, pct=False):
    if v is None:
        return "—"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pct:
        return f"{f * 100:.1f}%"
    if abs(f) >= 1e8:
        return f"{f / 1e8:.2f}亿"
    return f"{f:.2f}"


def render_md(args, rows, members, period) -> str:
    L = [
        "---",
        f"title: 行业快照 · {args.industry or '全行业'} · {period}",
        "type: source",
        "doc: industry_snapshot",
        f"period: {period}",
        f"industry: {args.industry or ''}",
        "tags: [行业, 快照]",
        'sources: ["VPS fintech_db：industry_profile / sw_industry / sw_member / income_statement"]',
        "---",
        "",
        f"# 行业快照 · {args.industry or '全行业'}（{period}）",
        "",
        f"> 口径：报告期 {period}（{period[:4]} 年）。**不可与其它报告期混比**；金额单位元。",
        "> 来源：`industry_profile`（Tushare 汇总）+ `sw_industry/sw_member`（申万分类）。",
        "",
        "| 行业 | 成分数 | 营收合计 | 净利合计 | 营收增速 | 净利增速 | 毛利中位 | ROE中位 | PE中位 | PB中位 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        L.append("| {ind} | {n} | {rev} | {np} | {ry} | {ny} | {gm} | {roe} | {pe} | {pb} |".format(
            ind=r.get("industry_name"), n=r.get("n_stocks"),
            rev=fmt(r.get("revenue_sum")), np=fmt(r.get("np_sum")),
            ry=fmt(r.get("revenue_yoy"), pct=True), ny=fmt(r.get("np_yoy"), pct=True),
            gm=fmt(r.get("gross_margin_med"), pct=True), roe=fmt(r.get("roe_med"), pct=True),
            pe=fmt(r.get("pe_med")), pb=fmt(r.get("pb_med"))))
    if members:
        L += ["", f"## {args.industry} 成分股营收 TOP{len(members)}（{period}）", "",
              "| 代码 | 营收 | 归母净利 |", "|---|---|---|"]
        for r in members:
            L.append(f"| {r['ts_code']} | {fmt(r['revenue'])} | {fmt(r['net_profit'])} |")
    L += ["", "## 数据缺口", "",
          "- 产业链上下游不在本页：先用 VPS `industry_chain`（6 条链/45 个二级行业），缺的靠年报定向抽取。",
          "- 行业判断（景气、陷阱、跟踪清单）写 `wiki/syntheses/<行业>.md`，本页只出数。",
          ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="行业汇总快照（引擎④ 输入）")
    ap.add_argument("--industry", default=None, help="申万二级行业名，留空=全部行业")
    ap.add_argument("--period", default="", help="报告期，留空取 industry_profile 最新一期")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    sql = SQL_OVERVIEW.read_text(encoding="utf-8")
    sql = "\n".join(l for l in sql.splitlines() if not l.lstrip().startswith("#"))
    flt = "TRUE" if not args.industry else f"industry_name = '{args.industry.replace(chr(39), chr(39)*2)}'"
    sql = sql.replace("{{filter}}", flt).replace("{{limit}}", str(min(args.limit, 1000)))
    data = call_tool(cfg, "query_sql", {"sql": sql})
    rows = [dict(zip(data["columns"], r)) for r in data["rows"]]
    period = rows[0]["end_date"] if rows else (args.period or "unknown")

    members = []
    if args.industry:
        m_sql = MEMBERS_SQL.format(ind=args.industry.replace("'", "''"), period=period)
        m = call_tool(cfg, "query_sql", {"sql": m_sql})
        members = [dict(zip(m["columns"], r)) for r in m["rows"]]

    out = json.dumps(rows, ensure_ascii=False, indent=1) if args.json else render_md(args, rows, members, period)
    print(out)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out + "\n", encoding="utf-8")
        print(f"\n已写入 {p}（{len(rows)} 个行业）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
