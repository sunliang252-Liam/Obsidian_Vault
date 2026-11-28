#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""seat_game.py — 生成「席位画像」页面（龙虎榜 × 资金结构 × 席位行为）。

数据来自本地已落盘的 Tushare 三张表（由 ann-daily 的 tushare_collect.py 生成）：
    <market-dir>/top_list.json     上榜个股与净额
    <market-dir>/top_inst.json     机构 / 营业部席位明细
    <market-dir>/block_trade.json  大宗交易

依赖 lhb-analyzer skill 的两个脚本（profile.py 出 JSON、annotate.py 出文本）。
只读行情数据，写一个 raw/daily/<date>_席位画像.md（同日重跑覆盖）。

用法:
    python tools/seat_game.py --date 2026-11-27
    python tools/seat_game.py --date 2026-11-27 --market-dir ".../data/market/2026-11-27" --top 20

默认路径:
    market-dir = <work>/data/market/<date>（work = reports/ann-daily）
    out        = <vault>/raw/daily/<date>_席位画像.md
    skill      = %USERPROFILE%/.dsh/skills/lhb-analyzer/scripts

红线:
    · 不做身份认定：营业部名称 ≠ 某个游资/机构；
    · 龙虎榜是有偏样本，不代表全市场资金流；
    · 只描述当日，不预测走势，不构成投资建议。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
HOME = Path(os.path.expanduser("~"))
DEFAULT_WORK = HOME / "Documents" / "deepseek-harness" / "default-workspace" / "reports" / "ann-daily"
DEFAULT_SKILL = HOME / ".dsh" / "skills" / "lhb-analyzer" / "scripts"


def run_json(py: str, script: Path, *args: str) -> dict:
    r = subprocess.run([py, str(script), *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"{script.name} 失败：{r.stderr.strip()[:400]}")
    return json.loads(r.stdout)


def run_text(py: str, script: Path, *args: str) -> str:
    r = subprocess.run([py, str(script), *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout


def render(date: str, prof: dict, ann: str, top: int) -> str:
    ms = prof.get("market_struct_wan", {})
    blk = prof.get("block", {})
    L, A = [], None
    out: list[str] = []
    def a(s=""):
        out.append(s)

    a("---")
    a(f"title: {date} 席位画像")
    a("type: source")
    a("doc: seat_profile")
    a(f"date: {date}")
    a("tags: [龙虎榜, 席位, 资金]")
    a('sources: ["Tushare top_list / top_inst / block_trade（tushare_collect 落盘）"]')
    a("---")
    a("")
    a(f"# {date} 席位画像")
    a("")
    a(f"> 数据日：{date}（收盘后）。来源：Tushare `top_list` / `top_inst` / `block_trade`，经 `ann-daily/tushare_collect.py` 落盘。")
    a("> 口径：龙虎榜只覆盖异动上榜股票，是**有偏样本**；营业部背后是谁**无法认定**，俗称仅作提示。")
    a("")
    a("## 一、资金结构（万元，龙虎榜口径）")
    a("")
    a("| 类别 | 净额(万) |")
    a("|---|---|")
    for k in ("机构专用", "北向", "散户集合", "营业部"):
        a(f"| {k} | {ms.get(k, 0):+,.0f} |")
    a("")
    a(f"- 上榜个股：{prof.get('stocks_on_board')} 只；活跃席位：{prof.get('seats_total')} 家。")
    a("")
    a(f"## 二、活跃席位 TOP{top}（按净额绝对值）")
    a("")
    a("```")
    a(ann.strip())
    a("```")
    a("")
    a("## 三、行为画像（数据计算，不依赖传闻）")
    a("")
    a("| 席位 | 净额(万) | 买(万) | 卖(万) | 上榜数 | 均涨幅 | 涨停占比 | 低吸占比 | 双向性 | 手法 |")
    a("|---|---|---|---|---|---|---|---|---|---|")
    for p in prof.get("top_profiles", []):
        seat = p["seat"].replace("股份有限公司", "").replace("证券营业部", "营业部")
        a(f"| {seat} | {p['net_wan']:+,.0f} | {p['buy_wan']:,.0f} | {p['sell_wan']:,.0f} | {p['stocks']} | {p['avg_chg']:+.1f}% | {p['limit_ratio']:.0%} | {p['dip_ratio']:.0%} | {p['dual']:.2f} | {p['style']} |")
    a("")
    a("> 双向性接近 0.5 → 可能只是通道/量化，不代表单边看多。")
    a("")
    a("## 四、资金属性与限制")
    a("")
    a(f"- 大宗交易笔数：{blk.get('count', 0)}")
    a("1. **不做身份认定**：营业部名称不等于某个游资或机构，同一营业部服务大量客户。")
    a("2. 龙虎榜是**有偏样本**：只看到异动上榜的股票，不代表全市场资金流。")
    a("3. 俗称库 `seats.json` 未收录的席位留空——**留空占比本身是信号**。")
    a("4. 席位动作只描述当日，**不代表后续走势**；不构成投资建议。")
    a("")
    a("## 来源表")
    a("")
    a("| 内容 | 来源 | 日期 |")
    a("|---|---|---|")
    a(f"| 龙虎榜买卖明细、机构/营业部席位 | Tushare `top_inst` | {date} |")
    a(f"| 上榜个股与净额 | Tushare `top_list` | {date} |")
    a(f"| 大宗交易 | Tushare `block_trade` | {date} |")
    a("| 席位俗称（仅提示） | `lhb-analyzer/data/seats.json` | 生成时读取 |")
    a("")
    a("## 数据缺口")
    a("")
    a("- 与十大股东（`top10_holders`，季度、含限售）的交叉尚未接入：本页只做龙虎榜席位画像。")
    a("- 3 个月营业部滚动表 `stock_lhb_branches_3m` 在 VPS 侧停在 2026-09-18，未重建。")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="生成席位画像（龙虎榜口径）")
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--market-dir", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--py", default=sys.executable)
    ap.add_argument("--skill-dir", default=str(DEFAULT_SKILL))
    args = ap.parse_args()

    date = args.date
    market = Path(args.market_dir) if args.market_dir else DEFAULT_WORK / "data" / "market" / date
    out = Path(args.out) if args.out else VAULT / "raw" / "daily" / f"{date}_席位画像.md"
    skill = Path(args.skill_dir)

    for name in ("top_list.json", "top_inst.json", "block_trade.json"):
        if not (market / name).is_file():
            print(f"缺少 {market / name}：先跑 ann-daily 的 tushare_collect.py", file=sys.stderr)
            return 2

    prof = run_json(args.py, skill / "profile.py", "--market-dir", str(market), "--top", "8")
    ann = run_text(args.py, skill / "annotate.py", "--market-dir", str(market), "--top", str(args.top))

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(date, prof, ann, args.top), encoding="utf-8")
    print(json.dumps({
        "written": str(out),
        "date": date,
        "stocks_on_board": prof.get("stocks_on_board"),
        "seats_total": prof.get("seats_total"),
        "market_struct_wan": prof.get("market_struct_wan"),
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
