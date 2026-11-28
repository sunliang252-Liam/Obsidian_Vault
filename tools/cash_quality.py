#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cash_quality.py — 引擎① 现金质量快照（EBITDA / FCF，年报口径）。

数据来源：VPS 只读 SQL（ro-sql MCP）上的 fintech_db，SQL 原文见 tools/sql/cash_quality.sql。
取数优先级（按实测空值率）：
    EBITDA: income_statement.ebitda（年报 99.8%）→ fina_indicator.ebitda → ebit + 折旧摊销
    FCF:    cash_flow_statement.free_cashflow（空 10.5%）→ 经营现金流 − 资本开支
两者都缺 → 标 none，计算时留空，不填数。

用法:
    python tools/cash_quality.py --period 20251231 --code 600519.SH
    python tools/cash_quality.py --period 20251231 --sw-l2 白酒Ⅱ
    python tools/cash_quality.py --period 20251231 --coverage        # 全市场覆盖率统计
    python tools/cash_quality.py --period 20251231 --sw-l2 白酒Ⅱ --out raw/daily/2026-11-29_现金质量_白酒Ⅱ.md

选项:
    --period    年报报告期（默认 20251231；引擎只用年报，季报不可混比）
    --code      单只代码（600519.SH）
    --sw-l2     申万二级行业名（与 raw/companies 目录名一致）
    --coverage  只输出覆盖率（按取数来源分组计数）
    --limit     行数上限（ro-sql 单次上限 1000，默认 500）
    --out       写入文件（.md 出表格，其他出 TSV）
    --json      机器可读

红线: 本工具只算数、不写标签、不给结论；标签沿用 business_profile.biz_type。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from vps_query import call_tool, load_config  # noqa: E402

SQL_FILE = HERE / "sql" / "cash_quality.sql"


def run_sql(cfg: dict, sql: str) -> dict:
    return call_tool(cfg, "query_sql", {"sql": sql})


def build_filter(args) -> str:
    if args.code:
        return f"i.ts_code = '{args.code}'"
    if args.sw_l2:
        ind = args.sw_l2.replace("'", "''")
        return ("i.ts_code IN (SELECT m.con_code FROM sw_member m "
                "JOIN sw_industry s ON s.index_code = m.index_code "
                f"WHERE s.level = 'L2' AND s.industry_name = '{ind}')")
    return "TRUE"


def coverage_sql(period: str) -> str:
    return f"""
WITH base AS (
    SELECT i.ts_code,
           i.ebitda AS ebitda_income,
           f.ebitda AS ebitda_fina,
           i.ebit,
           cf.free_cashflow,
           cf.n_cashflow_act,
           cf.c_pay_acq_const_fiolta
    FROM income_statement i
    LEFT JOIN fina_indicator f ON f.ts_code = i.ts_code AND f.end_date = i.end_date
    LEFT JOIN cash_flow_statement cf ON cf.ts_code = i.ts_code AND cf.end_date = i.end_date
    WHERE i.end_date = '{period}' AND i.revenue IS NOT NULL
)
SELECT
    CASE WHEN ebitda_income IS NOT NULL THEN 'income.ebitda'
         WHEN ebitda_fina IS NOT NULL THEN 'fina.ebitda'
         WHEN ebit IS NOT NULL THEN 'ebit+DA'
         ELSE 'none' END AS ebitda_source,
    CASE WHEN free_cashflow IS NOT NULL THEN 'cashflow.free_cashflow'
         WHEN n_cashflow_act IS NOT NULL AND c_pay_acq_const_fiolta IS NOT NULL
              THEN 'ocf-capex'
         ELSE 'none' END AS fcf_source,
    count(*) AS n
FROM base
GROUP BY 1, 2
ORDER BY n DESC
LIMIT 50
"""


def derive(row: dict) -> dict:
    row = {k: (None if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))) else v)
           for k, v in row.items()}
    rev = row.get("revenue")
    prof = row.get("net_profit")
    ebitda = row.get("ebitda")
    fcf = row.get("fcf")
    capex = row.get("capex")
    out = dict(row)
    out["ebitda_margin"] = round(ebitda / rev, 4) if ebitda is not None and rev else None
    out["fcf_to_ni"] = round(fcf / prof, 4) if fcf is not None and prof else None
    out["capex_intensity"] = round(capex / rev, 4) if capex is not None and rev else None
    return out


def fmt(v, nd=2, pct=False):
    if v is None:
        return "—"
    if isinstance(v, (int,)) and not pct:
        return f"{v:,}"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pct:
        return f"{f * 100:.1f}%"
    if abs(f) >= 1e8:
        return f"{f / 1e8:.2f}亿"
    if abs(f) >= 1e4:
        return f"{f / 1e4:.1f}万"
    return f"{f:.{nd}f}"


def render_md(args, rows: list[dict]) -> str:
    title = args.sw_l2 or args.code or "全市场"
    L = [
        "---",
        f"title: 现金质量快照 · {title} · {args.period}",
        "type: source",
        "doc: cash_quality",
        f"period: {args.period}",
        f"asof: {args.period[:4]}年报",
        "tags: [财务, EBITDA, FCF]",
        'sources: ["VPS fintech_db：income_statement / fina_indicator / cash_flow_statement"]',
        "---",
        "",
        f"# 现金质量快照 · {title}（{args.period[:4]} 年报）",
        "",
        f"> 口径：**年报**（{args.period}），不与季报/半年报混比。金额单位为元。",
        "> 取数：EBITDA 优先 `income.ebitda` → `fina.ebitda` → `ebit+折旧摊销`；FCF 优先 `cashflow.free_cashflow` → `经营现金流−资本开支`。",
        "",
        "| 代码 | 营收 | 归母净利 | EBITDA | EBITDA率 | FCF | FCF/净利 | 资本开支强度 | EBITDA来源 | FCF来源 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        L.append("| {ts} | {rev} | {np} | {eb} | {m} | {fcf} | {fni} | {ci} | {so} | {fo} |".format(
            ts=r["ts_code"], rev=fmt(r.get("revenue")), np=fmt(r.get("net_profit")),
            eb=fmt(r.get("ebitda")), m=fmt(r.get("ebitda_margin"), pct=True),
            fcf=fmt(r.get("fcf")), fni=fmt(r.get("fcf_to_ni")),
            ci=fmt(r.get("capex_intensity"), pct=True),
            so=r.get("ebitda_source"), fo=r.get("fcf_source")))
    L += ["", "## 数据缺口", "",
          "- 财务标签（现金牛/稳健造血等）**本工具不产出**，沿用 `business_profile.biz_type` 与 `quality_score`。",
          "- 银行/保险/券商/地产的 FCF 口径失真，引用时须标「口径不适用/存疑」。",
          ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="引擎① 现金质量快照（EBITDA/FCF，年报口径）")
    ap.add_argument("--period", default="20251231")
    ap.add_argument("--code")
    ap.add_argument("--sw-l2", dest="sw_l2")
    ap.add_argument("--coverage", action="store_true")
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    if args.coverage:
        data = run_sql(cfg, coverage_sql(args.period))
        rows = [dict(zip(data["columns"], r)) for r in data["rows"]]
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=1))
        else:
            print(f"== {args.period[:4]} 年报 EBITDA/FCF 覆盖率 ==")
            print(f"{'EBITDA来源':<20} {'FCF来源':<26} {'家数':>6}")
            for r in rows:
                print(f"{r['ebitda_source']:<20} {r['fcf_source']:<26} {r['n']:>6}")
        return 0

    sql = SQL_FILE.read_text(encoding="utf-8")
    sql = "\n".join(l for l in sql.splitlines() if not l.lstrip().startswith("#"))
    sql = (sql.replace("{{period}}", args.period)
              .replace("{{filter}}", build_filter(args))
              .replace("{{limit}}", str(min(args.limit, 1000))))
    data = run_sql(cfg, sql)
    rows = [derive(dict(zip(data["columns"], r))) for r in data["rows"]]

    if args.json:
        out = json.dumps(rows, ensure_ascii=False, indent=1)
    else:
        out = render_md(args, rows)
    print(out)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out + "\n", encoding="utf-8")
        print(f"\n已写入 {p}（{len(rows)} 行）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
