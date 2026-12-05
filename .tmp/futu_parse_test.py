# -*- coding: utf-8 -*-
"""验证：从富途三张财报里解析出评分所需字段（FY 最新年度）。"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
EXE = os.path.join(os.environ["LOCALAPPDATA"], "FutuCLI", "bin", "futu.exe")


def call(args):
    p = subprocess.run([EXE] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return json.loads(p.stdout)


def item_map(report):
    return {i.get("display_name"): i.get("data") for i in (report.get("item_list") or [])}


def main():
    code = sys.argv[1] if len(sys.argv) > 1 else "HK.00700"
    out = {}
    for st, key in ((1, "income"), (2, "balance"), (3, "cashflow")):
        j = call(["financials", code, "--statement-type", str(st),
                  "--count", "6", "--format", "json"])
        rl = (j.get("data") or {}).get("report_list") or []
        out[key] = rl
        print(f"== {key}: {len(rl)} 期")
        for r in rl[:3]:
            print("  ", r.get("fiscal_year"), r.get("period_text") or r.get("date_time"),
                  r.get("currency_code"), r.get("accounting_standards"))
    # 打印 FY 的字段
    if out["income"]:
        fy = out["income"][0]
        m = item_map(fy)
        print("\n利润表字段样例:", list(m.items())[:8])
        for k in ["Total Revenue", "Operating Revenue", "Net Income",
                  "Net Income Attributable to Shareholders", "Operating Income"]:
            print(f"  {k}: {m.get(k)}")
    if out["balance"]:
        m = item_map(out["balance"][0])
        for k in ["Total Equity", "Stockholders' Equity", "Total Assets"]:
            print(f"  BS {k}: {m.get(k)}")
    if out["cashflow"]:
        m = item_map(out["cashflow"][0])
        for k in ["Operating Cash Flow", "Purchase of Fixed Assets",
                  "Purchase of Intangible Assets", "Net cash flow from investing"]:
            print(f"  CF {k}: {m.get(k)}")


if __name__ == "__main__":
    main()
