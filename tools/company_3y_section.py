#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""company_3y_section.py — 把 2023–2025 年报三年财务数据放到公司档案页「前面」。

用法:
    python tools/company_3y_section.py --industry 白酒Ⅱ
    python tools/company_3y_section.py --codes 600519,000858 --refresh-links
    python tools/company_3y_section.py --all

规则:
    - 区块插在 H1 标题之后、正文之前；重复运行是幂等的（先删旧块再插）。
    - 表头年份直接链到该年度报告 PDF（东方财富公告库），点击即可阅读；
      链接缓存：wiki/_data/annual_report_links.json（--refresh-links 可重取）。
    - 不改动原有正文；金额单位亿元；比率为指标/营收；不做投资建议。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "wiki" / "_data" / "2026-12-06_全市场财务评分_FY2023-2025.json"
LINKS = ROOT / "wiki" / "_data" / "annual_report_links.json"
RAW = ROOT / "raw" / "companies"

START = "<!-- score-3y:start -->"
END = "<!-- score-3y:end -->"
YEARS = ("2023", "2024", "2025")
FIN_L1 = {"银行", "非银金融"}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def yi(v):
    return "—" if v is None else f"{v / 1e8:,.2f}"


def pct(v):
    return "—" if v is None else f"{v * 100:.1f}%"


def roe(v):
    return "—" if v is None else f"{v:.2f}%"


def sc(v):
    return "—" if v is None else f"{v:.1f}"


# ---------------------------------------------------------------- 年报链接

def _get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch_links(code: str) -> dict:
    """返回 {year: {"title":..., "url":...}}，标题形如「2025年年度报告」。"""
    out = {}
    for page in (1, 2):
        u = ("https://np-anotice-stock.eastmoney.com/api/security/ann?"
             f"sr=-1&page_size=100&page_index={page}&ann_type=A"
             f"&client_source=web&stock_list={code}&f_node=1")
        try:
            d = _get_json(u)
        except Exception:
            break
        items = (d.get("data") or {}).get("list") or []
        if not items:
            break
        for it in items:
            title = (it.get("title") or "").split(":")[-1]
            art = it.get("art_code")
            if not art:
                continue
            for y in YEARS:
                if y in out:
                    continue
                # 兼容「2023年年度报告」与「2023年度报告」两种写法
                if (f"{y}年年度报告" in title or f"{y}年度报告" in title) and "摘要" not in title:
                    out[y] = {"title": title,
                              "url": f"https://pdf.dfcfw.com/pdf/H2_{art}_1.pdf"}
        if len(out) == len(YEARS):
            break
        time.sleep(0.3)
    return out


def load_link_cache() -> dict:
    if LINKS.is_file():
        try:
            return json.loads(LINKS.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_link_cache(cache: dict) -> None:
    LINKS.parent.mkdir(parents=True, exist_ok=True)
    LINKS.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- 页面区块

def section(name: str, h: dict, links: dict, financial: bool = False) -> str:
    g = lambda k, y: (h.get(y) or {}).get(k)
    head = []
    for y in YEARS:
        url = (links.get(y) or {}).get("url")
        head.append(f"[{y}]({url})" if url else y)
    if financial:
        rows = [
            ("ROE", [roe(g("roe", y)) for y in YEARS]),
            ("EBITDA（亿元）", ["—"] * 3),
            ("EBITDA率", ["—"] * 3),
            ("FCF（亿元）", ["—"] * 3),
            ("FCF率", ["—"] * 3),
            ("OCF（亿元）", ["—"] * 3),
            ("OCF率", ["—"] * 3),
            ("综合评分", [sc(g("score", y)) for y in YEARS]),
        ]
    else:
        rows = [
            ("ROE", [roe(g("roe", y)) for y in YEARS]),
            ("EBITDA（亿元）", [yi(g("ebitda", y)) for y in YEARS]),
            ("EBITDA率", [pct(g("ebitda_margin", y)) for y in YEARS]),
            ("FCF（亿元）", [yi(g("fcf", y)) for y in YEARS]),
            ("FCF率", [pct(g("fcf_margin", y)) for y in YEARS]),
            ("OCF（亿元）", [yi(g("ocf", y)) for y in YEARS]),
            ("OCF率", [pct(g("ocf_margin", y)) for y in YEARS]),
            ("综合评分", [sc(g("score", y)) for y in YEARS]),
        ]
    L = [
        START,
        "## 📊 三年财务（2023–2025，年报口径）",
        "",
        f"> 数据源：`wiki/_data/2026-12-06_全市场财务评分_FY2023-2025.json`（VPS 只读库 fintech_db）｜"
        f"金额单位：亿元｜综合评分 = 全市场相对分位（0–100）。表头年份可直接点击阅读当年年度报告。",
        "> 口径：各年年报（12-31）独立取数、独立评分；三年分位池每年不同，跨年看方向，"
        "不直接比分数高低。本表只做数据陈列，不构成投资建议。",
        "",
        "| 指标 | " + " | ".join(head) + " |",
        "|---:|---:|---:|---:|",
    ]
    for label, vals in rows:
        L.append(f"| {label} | {vals[0]} | {vals[1]} | {vals[2]} |")
    L += [""]
    if financial:
        L.append("> 本股属金融业：现金流受存贷款扰动，FCF/OCF/EBITDA 口径不适用（表中留空），"
                 "仅展示 ROE 与综合评分。")
    L += [
        "",
        "> 读法（口径定义）：",
        "> - **EBITDA** = 净利润 + 所得税 + 利息 + 折旧摊销 = EBIT + 折旧摊销；"
        "扣除折旧/利息/所得税前的经营利润，通常高于净利润，但不等于现金流。",
        "> - **FCF** = OCF − 资本开支（购建固定资产、无形资产等支付的现金）；"
        "受扩产、税费与预收款节奏影响，单年波动不等于恶化。",
        "> - **OCF** = 经营活动产生的现金流量净额（净利润 ± 折旧摊销等非现金项 ± 营运资金变动）。",
        "> - **ROE** = 归母净利润 ÷ 平均归母净资产；各项比率为「指标 ÷ 营业收入」。",
        "> 重资产行业折旧大、加回项大，EBITDA 与净利润差距更大，不宜跨行业比高低，只适合同行业看趋势。",
        END,
    ]
    return "\n".join(L)


def find_file(note: str) -> Path | None:
    hits = list(RAW.rglob(f"{note}.md"))
    return hits[0] if hits else None


def strip_block(text: str) -> str:
    return re.sub(r"\n?" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", "\n", text, flags=re.S)


def insert_front(text: str, block: str) -> str:
    m = re.search(r"\A---\s*\n.*?\n---\s*\n", text, re.S)
    start = m.end() if m else 0
    rest = text[start:]
    hm = re.search(r"^# .*$", rest, re.M)
    if hm:
        pos = start + hm.end()
        return text[:pos] + "\n\n" + block + text[pos:]
    return text[:start] + "\n" + block + "\n" + text[start:]


def main() -> int:
    ap = argparse.ArgumentParser(description="把三年财务数据放到公司档案页前面")
    ap.add_argument("--industry")
    ap.add_argument("--codes")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--refresh-links", action="store_true", help="重新抓取年报 PDF 链接")
    args = ap.parse_args()

    data = json.loads(DATA.read_text(encoding="utf-8"))
    comps = data["companies"]
    if args.industry:
        sel = [c for c in comps if c.get("l2") == args.industry]
    elif args.codes:
        codes = {x.strip() for x in args.codes.split(",") if x.strip()}
        sel = [c for c in comps if c["ts_code"][:6] in codes]
    elif args.all:
        sel = comps
    else:
        raise SystemExit("需要 --industry / --codes / --all 之一")

    cache = load_link_cache()
    n_ok = n_skip = n_no = 0
    for c in sel:
        note = c.get("note")
        if not note:
            n_no += 1
            continue
        path = find_file(note)
        if not path:
            n_no += 1
            continue
        if not c.get("history"):
            n_skip += 1
            continue
        code = c["ts_code"][:6]
        links = cache.get(c["ts_code"])
        if args.refresh_links or not links or len(links) < len(YEARS):
            links = fetch_links(code)
            cache[c["ts_code"]] = links
        text = path.read_text(encoding="utf-8")
        text = strip_block(text)
        text = insert_front(text, section(c["name"], c["history"], links or {},
                                          financial=(c.get("l1") in FIN_L1)))
        if not args.dry:
            path.write_text(text, encoding="utf-8")
        n_ok += 1
        print(f"[{'dry' if args.dry else 'write'}] {path.relative_to(ROOT)} links={len(links or {})}",
              file=sys.stderr)

    if not args.dry:
        save_link_cache(cache)
    print(f"完成：公司 {n_ok} 家，无历史 {n_skip} 家，无档案 {n_no} 家；dry={args.dry}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
