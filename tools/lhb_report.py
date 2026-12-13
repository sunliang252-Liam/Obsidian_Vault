# -*- coding: utf-8 -*-
"""lhb_report.py — 生成每日龙虎榜日报（Markdown），可选直接发邮件。

数据源：本机 fintech_db 的 stock_top_list / stock_top_inst（Tushare 口径）+ sw_member/sw_industry
输出：raw/daily/YYYY-MM-DD_龙虎榜日报.md

用法:
    python tools/lhb_report.py                  # 生成最近一交易日的日报
    python tools/lhb_report.py --date 20261210  # 指定日期
    python tools/lhb_report.py --send           # 生成并发邮件（用 ~/.dsh/config/mail.json）
    python tools/lhb_report.py --send --to a@b.com
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "raw" / "daily"
MAIL_CFG = Path.home() / ".dsh" / "config" / "mail.json"


def q(sql: str) -> list[list]:
    cfg = json.loads((Path.home() / ".dsh" / "config" / "ro_sql.json").read_text(encoding="utf-8"))
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "query_sql", "arguments": {"sql": sql}}}).encode()
    req = urllib.request.Request(cfg["base"], data=body, headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {cfg['token']}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as r:
        j = json.loads(r.read().decode())
    if j.get("error"):
        raise SystemExit(f"SQL 失败: {j['error']}")
    return (j["result"]["structuredContent"]["data"]["rows"]) or []


def yi(v) -> str:
    try:
        return f"{float(v)/1e8:,.2f}"
    except (TypeError, ValueError):
        return "—"


def pct(v) -> str:
    try:
        return f"{float(v):+.2f}%"
    except (TypeError, ValueError):
        return "—"


def build(date: str) -> tuple[str, dict]:
    rows = q(f"select count(*), sum(net_amount), sum(l_buy), sum(l_sell) from stock_top_list where trade_date='{date}'")
    n, net, lbuy, lsell = rows[0][0], rows[0][1], rows[0][2], rows[0][3]
    if not n:
        raise SystemExit(f"{date} 无龙虎榜数据")

    top_buy = q(f"""select ts_code, name, close, pct_change, net_amount, l_buy, l_sell, reason
                    from stock_top_list where trade_date='{date}'
                    order by net_amount desc nulls last limit 10""")
    top_sell = q(f"""select ts_code, name, close, pct_change, net_amount, l_buy, l_sell, reason
                     from stock_top_list where trade_date='{date}'
                     order by net_amount asc nulls last limit 10""")

    inst = q(f"""select
                   count(*) filter (where exalter like '%机构%') as inst_rows,
                   sum(buy) filter (where exalter like '%机构%') as inst_buy,
                   sum(sell) filter (where exalter like '%机构%') as inst_sell,
                   sum(net_buy) filter (where exalter like '%机构%') as inst_net,
                   count(distinct ts_code) filter (where exalter like '%机构%') as inst_stocks,
                   sum(net_buy) filter (where exalter not like '%机构%') as seat_net
                 from stock_top_inst where trade_date='{date}'""")
    i_rows, i_buy, i_sell, i_net, i_stocks, s_net = inst[0]

    top_seat_buy = q(f"""select exalter, count(distinct ts_code) n, sum(net_buy) net
                         from stock_top_inst where trade_date='{date}' and exalter not like '%机构%'
                         group by 1 order by net desc nulls last limit 8""")
    top_seat_sell = q(f"""select exalter, count(distinct ts_code) n, sum(net_buy) net
                          from stock_top_inst where trade_date='{date}' and exalter not like '%机构%'
                          group by 1 order by net asc nulls last limit 5""")

    recent = q(f"select distinct trade_date::text from stock_top_list where trade_date <= '{date}' order by 1 desc limit 3")
    dates = [r[0] for r in recent]
    repeat = []
    if len(dates) >= 2:
        inlist = ",".join(f"'{d}'" for d in dates)
        repeat = q(f"""select ts_code, max(name) name, count(distinct trade_date) days, sum(net_amount) net
                       from stock_top_list where trade_date in ({inlist})
                       group by 1 having count(distinct trade_date) >= 2
                       order by days desc, net desc limit 10""")

    ind = q(f"""with m as (
                  select distinct on (con_code) con_code, index_code
                  from sw_member where (out_date is null or out_date = '' or out_date > '{date}')
                  order by con_code, in_date desc
                )
                select coalesce(i.industry_name,'(未分类)') ind, count(*) n, sum(t.net_amount) net
                from stock_top_list t
                left join m on m.con_code = t.ts_code
                left join sw_industry i on i.index_code = m.index_code and i.level='L2'
                where t.trade_date='{date}'
                group by 1 order by 3 desc nulls last limit 12""")

    lines = []
    lines.append("---")
    lines.append(f"title: 龙虎榜日报 {date[:4]}-{date[4:6]}-{date[6:]}")
    lines.append(f"date: {date[:4]}-{date[4:6]}-{date[6:]}")
    lines.append(f"total: {n}")
    lines.append(f"focus: {len(top_buy)}")
    lines.append("type: source")
    lines.append("tags: [龙虎榜, 资金面, 每日日报]")
    lines.append(f"created: {date[:4]}-{date[4:6]}-{date[6:]}")
    lines.append(f"updated: {date[:4]}-{date[4:6]}-{date[6:]}")
    lines.append("sources: [\"本机 fintech_db：stock_top_list / stock_top_inst / sw_member / sw_industry（Tushare 口径）\"]")
    lines.append("status: active")
    lines.append("---")
    lines.append("")
    lines.append(f"# 龙虎榜日报 {date[:4]}-{date[4:6]}-{date[6:]}")
    lines.append("")
    lines.append("> 口径：Tushare `top_list` / `top_inst`，金额单位亿元；「机构」指 `机构专用`/`机构投资者` 席位。")
    lines.append("> 本文只陈述当日资金事实，不构成投资建议，不写目标价。")
    lines.append("")
    lines.append("## 今日机会速览")
    lines.append("")
    lines.append(f"- 上榜个股：**{n} 只**")
    lines.append(f"- 龙虎榜净买入合计：**{yi(net)} 亿**（买 {yi(lbuy)} 亿 / 卖 {yi(lsell)} 亿）")
    lines.append(f"- 机构席位净买入：**{yi(i_net)} 亿**，涉及 **{i_stocks} 只**")
    lines.append(f"- 营业部席位净买入：**{yi(s_net)} 亿**")
    lines.append("")
    lines.append("## 机会区：净买入 TOP10")
    lines.append("")
    lines.append("| 代码 | 名称 | 收盘 | 涨跌 | 净买入(亿) | 买入(亿) | 卖出(亿) | 上榜原因 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in top_buy:
        lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {pct(r[3])} | **{yi(r[4])}** | {yi(r[5])} | {yi(r[6])} | {r[7] or ''} |")
    lines.append("")
    lines.append("## 风险警示区：净卖出 TOP10")
    lines.append("")
    lines.append("| 代码 | 名称 | 收盘 | 涨跌 | 净卖出(亿) | 上榜原因 |")
    lines.append("|---|---|---|---|---|---|")
    for r in top_sell:
        lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {pct(r[3])} | {yi(r[4])} | {r[7] or ''} |")
    lines.append("")
    lines.append("## 席位结构")
    lines.append("")
    lines.append("### 净买入营业部 TOP8")
    lines.append("")
    lines.append("| 营业部 | 涉及个股 | 净买入(亿) |")
    lines.append("|---|---|---|")
    for r in top_seat_buy:
        lines.append(f"| {r[0]} | {r[1]} | {yi(r[2])} |")
    lines.append("")
    lines.append("### 净卖出营业部 TOP5")
    lines.append("")
    lines.append("| 营业部 | 涉及个股 | 净卖出(亿) |")
    lines.append("|---|---|---|")
    for r in top_seat_sell:
        lines.append(f"| {r[0]} | {r[1]} | {yi(r[2])} |")
    lines.append("")
    lines.append("## 连续上榜")
    lines.append("")
    if repeat:
        lines.append("| 代码 | 名称 | 近3日上榜次数 | 累计净买入(亿) |")
        lines.append("|---|---|---|---|")
        for r in repeat:
            lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {yi(r[3])} |")
    else:
        lines.append("近 3 个交易日无连续上榜个股。")
    lines.append("")
    lines.append("## 行业分布（申万 L2，按净买入）")
    lines.append("")
    lines.append("| 行业 | 上榜只数 | 净买入(亿) |")
    lines.append("|---|---|---|")
    for r in ind:
        lines.append(f"| {r[0]} | {r[1]} | {yi(r[2])} |")
    lines.append("")
    lines.append("## 数据缺口")
    lines.append("")
    lines.append("- 席位归类为规则判断（`exalter` 含「机构」视为机构席位），未做游资/量化/散户的真人识别；")
    lines.append("- 同一营业部不同分店不做归并；")
    lines.append("- 上榜原因来自 Tushare `reason` 字段原样展示，未做二次解读。")
    lines.append("")
    return "\n".join(lines), {"date": date, "total": n, "inst_net": i_net}


def send(report_path: Path, subject: str, to: list[str] | None) -> int:
    script = ROOT / "tools" / "send_report_mail.py"
    cmd = [sys.executable, str(script), "--report", str(report_path), "--subject", subject]
    if to:
        cmd += ["--to", *to]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(p.stdout.strip() or p.stderr.strip())
    return p.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--send", action="store_true")
    ap.add_argument("--to", nargs="*", default=None)
    args = ap.parse_args()

    date = args.date
    if not date:
        rows = q("select max(trade_date)::text from stock_top_list")
        date = str(rows[0][0])
        if not date:
            raise SystemExit("库里没有龙虎榜数据")
    date = date.replace("-", "")
    md, meta = build(date)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{date[:4]}-{date[4:6]}-{date[6:]}_龙虎榜日报.md"
    out.write_text(md, encoding="utf-8")
    print(f"已生成: {out}（上榜 {meta['total']} 只，机构净买入 {yi(meta['inst_net'])} 亿）")

    if args.send:
        subj = f"龙虎榜日报 {date[:4]}-{date[4:6]}-{date[6:]}｜上榜 {meta['total']} 只 · 机构净买入 {yi(meta['inst_net'])} 亿"
        return send(out, subj, args.to)
    return 0


if __name__ == "__main__":
    sys.exit(main())
