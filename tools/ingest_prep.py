#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ingest_prep.py — ingest 前「盘料」：先看 raw 里有什么、缺什么，再决定要不要取数。

不联网、不取数、不改任何文件，只读 vault 后打印一张「够不够开工」清单。

用法:
    python tools/ingest_prep.py 行业 白酒Ⅱ
    python tools/ingest_prep.py 公司 600519
    python tools/ingest_prep.py 日报 2026-11-27

选项:
    --days N     近 N 个工作日（默认 30）
    --asof DATE  以哪天为基准算「近 N 天」（默认今天）
    --json       机器可读输出

退出码:
    0  关键料齐全，可以开工
    1  存在缺口（会在清单末尾列出）

口径说明:
    · 「近 N 个工作日」用「周一到周五」近似，不含节假日；只用于估算覆盖，不当作交易日历。
    · 行业深读路径按本库现状：07_行业研究/行业深读/{行业}·深读.md
    · 行业名录：raw/companies/00_申万行业名录.md
"""

from __future__ import annotations

import argparse
import difflib
import itertools
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
DAILY = RAW / "daily"
COMPANIES = RAW / "companies"
INDUSTRY_DEEP = ROOT / "07_行业研究" / "行业深读"
RANK_FILE = ROOT / "07_行业研究" / "01_全行业排行明细.md"
PROSPERITY = ROOT / "07_行业研究" / "00_行业景气度总览.md"
RESEARCH = DAILY / "调研与互动"
INDEX = ROOT / "wiki" / "index.md"

DAILY_KINDS = [
    ("公告机会日报", "{d}_公告机会日报.md"),
    ("公告日报（盘后）", "{d}_公告机会日报-盘后.md"),
    ("龙虎榜明细", "{d}_龙虎榜明细.md"),
    ("资金异动", "{d}_资金异动.md"),
    ("席位画像", "{d}_席位画像.md"),
]

# AGENTS.md §3.1「ingest 行业必答 7 问」→ 各自依赖哪类料
Q7 = [
    ("① 一句话结论", "行业深读 + 近 30 天日报"),
    ("② 靠什么赚钱", "公司档案（主营构成）"),
    ("③ 景气与估值水位", "01_全行业排行明细 / 00_行业景气度总览（或 VPS industry_profile）"),
    ("④ 成员分层", "公司档案（现成「分层轴」字段）"),
    ("⑤ 陷阱", "行业深读 + 公告/调研"),
    ("⑥ 跟踪清单", "行业深读 + 日报"),
    ("⑦ 数据缺口", "以上缺什么就写什么"),
]


def workdays(asof: date, n: int) -> list[date]:
    out, d = [], asof
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


def read_head(p: Path, n: int = 80) -> str:
    try:
        with p.open(encoding="utf-8", errors="ignore") as f:
            return "".join(itertools.islice(f, n))
    except OSError:
        return ""


def frontmatter(p: Path) -> dict:
    text = read_head(p, 40)
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip().strip('"')
    return fm


def wiki_page(*parts: str) -> Path | None:
    p = ROOT / "wiki"
    for part in parts:
        p = p / part
    return p if p.is_file() else None


def company_files(industry: str) -> list[Path]:
    d = COMPANIES / industry
    if not d.is_dir():
        return []
    return sorted(p for p in d.glob("*.md") if re.match(r"^\d{6}_(SH|SZ|BJ)_", p.name))


def daily_coverage(asof: date, days: int) -> dict:
    want = [d.isoformat() for d in workdays(asof, days)]
    rows = {}
    for label, pattern in DAILY_KINDS:
        have = {f.name.split("_")[0] for f in DAILY.glob(pattern.format(d="*"))}
        rows[label] = [d for d in want if d in have]
    # 调研与互动：本库是「台账型」目录（00_总览 / 01_台账 …），不是按日文件；
    # 只有存在 YYYY-MM-DD_*.md 时才按日核算。
    per_day = [f for f in RESEARCH.glob("*.md")] if RESEARCH.is_dir() else []
    per_day = [f for f in per_day if re.match(r"^\d{4}-\d{2}-\d{2}_", f.name)]
    research_daily = bool(per_day)
    if research_daily:
        have = {f.name.split("_")[0] for f in per_day}
        rows["调研与互动"] = [d for d in want if d in have]
    return {"want": want, "rows": rows, "research_daily": research_daily}


def missing_days(have: list[str], want: list[str]) -> list[str]:
    s = set(have)
    return [d for d in want if d not in s]


def report_industry(industry: str, asof: date, days: int) -> dict:
    cf = company_files(industry)
    deep = INDUSTRY_DEEP / f"{industry}·深读.md"
    rank_hit = industry in read_head(RANK_FILE, 4000) if RANK_FILE.is_file() else False
    pros_hit = industry in read_head(PROSPERITY, 4000) if PROSPERITY.is_file() else False
    cov = daily_coverage(asof, days)
    per_day = [f.name[:10] for f in RESEARCH.glob("*.md") if re.match(r"^\d{4}-\d{2}-\d{2}_", f.name)] if RESEARCH.is_dir() else []
    research_page = COMPANIES / industry / f"00_{industry}_产业信息层级.md"
    syn = wiki_page("syntheses", f"{industry}.md")

    gaps = []
    if not cf:
        alldirs = [p.name for p in COMPANIES.iterdir() if p.is_dir()] if COMPANIES.is_dir() else []
        near = difflib.get_close_matches(industry, alldirs, n=3, cutoff=0.5)
        hint = f"（相近目录：{'、'.join(near)}）" if near else ""
        gaps.append(f"raw/companies/{industry}/ 无公司档案（目录不存在或为空）{hint}")
    if not deep.is_file():
        gaps.append(f"缺行业深读：07_行业研究/行业深读/{industry}·深读.md")
    if RANK_FILE.is_file() and not rank_hit:
        gaps.append("01_全行业排行明细 未命中该行业（排名口径可能缺失）")
    if PROSPERITY.is_file() and not pros_hit:
        gaps.append("00_行业景气度总览 未命中该行业")
    if not research_page.is_file():
        gaps.append(f"缺行业产业研究页：raw/companies/{industry}/00_{industry}_产业信息层级.md")
    for label, have in cov["rows"].items():
        miss = missing_days(have, cov["want"])
        if len(miss) > days * 0.5:
            gaps.append(f"{label} 近 {days} 个工作日只有 {len(have)} 天有料")

    return {
        "mode": "行业",
        "target": industry,
        "asof": asof.isoformat(),
        "companies": {"files": len(cf), "sample": [p.name for p in cf[:5]]},
        "industry_deep": {
            "path": str(deep.relative_to(ROOT)) if deep.is_file() else str(deep.relative_to(ROOT)),
            "exists": deep.is_file(),
            "kb": round(deep.stat().st_size / 1024, 1) if deep.is_file() else None,
            "updated": datetime.fromtimestamp(deep.stat().st_mtime).date().isoformat() if deep.is_file() else None,
        },
        "rank_file_hit": rank_hit,
        "prosperity_hit": pros_hit,
        "industry_research_page": {
            "exists": research_page.is_file(),
            "path": str(research_page.relative_to(ROOT)) if research_page.is_file() else None,
            "kb": round(research_page.stat().st_size / 1024, 1) if research_page.is_file() else None,
        },
        "wiki_synthesis": {
            "exists": bool(syn),
            "status": frontmatter(syn).get("status") if syn else None,
            "updated": frontmatter(syn).get("updated") if syn else None,
        },
        "daily": {k: {"days": len(v), "missing": missing_days(v, cov["want"])} for k, v in cov["rows"].items()},
        "research_daily": cov["research_daily"],
        "research_latest": max(per_day) if per_day else None,
        "q7": [{"q": q, "needs": needs} for q, needs in Q7],
        "gaps": gaps,
    }


def report_company(code: str, asof: date, days: int) -> dict:
    code = code.strip().upper()
    code = re.sub(r"\.(SH|SZ|BJ)$", "", code)
    hits = sorted(COMPANIES.glob(f"*/{code}_(SH|SZ|BJ)_*.md"))
    named = [p for p in COMPANIES.glob(f"*/{code}_*.md") if p not in hits]
    hits = hits or named

    cov = daily_coverage(asof, days)
    want = cov["want"]
    short = hits[0].stem.split("_", 2)[-1].replace("_", "") if hits else ""

    def mentioned(p: Path) -> bool:
        text = read_head(p, 400)
        return code in text or (short and short in text)

    daily_hits = {}
    for label, pattern in DAILY_KINDS:
        daily_hits[label] = [
            f.name for f in DAILY.glob(pattern.format(d="*")) if f.name.split("_")[0] in want and mentioned(f)
        ]
    research_hits = [
        f.name for f in (RESEARCH.glob("*.md") if RESEARCH.is_dir() else []) if mentioned(f)
    ]

    ent = None
    for p in (ROOT / "wiki" / "entities").glob("*.md"):
        if code in read_head(p, 40) or (hits and hits[0].stem.split("_")[-1] in read_head(p, 40)):
            ent = p
            break

    gaps = []
    if not hits:
        gaps.append(f"raw/companies 下找不到代码 {code} 的档案")
    if not any(daily_hits.values()):
        gaps.append(f"近 {days} 个工作日日报未提及该代码")
    if not research_hits:
        gaps.append("调研与互动 近 30 天未提及该代码")

    return {
        "mode": "公司",
        "target": code,
        "asof": asof.isoformat(),
        "company_file": {
            "path": str(hits[0].relative_to(ROOT)) if hits else None,
            "industry": hits[0].parent.name if hits else None,
            "kb": round(hits[0].stat().st_size / 1024, 1) if hits else None,
        },
        "daily_hits": {k: v[:5] for k, v in daily_hits.items() if v},
        "research_hits": research_hits[:5],
        "wiki_entity": str(ent.relative_to(ROOT)) if ent else None,
        "gaps": gaps,
    }


def report_daily(day: str, asof: date, days: int) -> dict:
    d = Path(day).stem
    files = sorted(DAILY.glob(f"{d}_*.md"))
    research = sorted(RESEARCH.glob(f"{d}_*.md")) if RESEARCH.is_dir() else []
    got = {f.name for f in files}
    rows = []
    for label, pattern in DAILY_KINDS:
        name = pattern.format(d=d)
        rows.append({"kind": label, "file": name, "exists": name in got})

    gaps = [f"{r['kind']} 缺 {r['file']}" for r in rows if not r["exists"]]
    if not research:
        gaps.append(f"调研与互动 缺 {d}_*.md")

    return {
        "mode": "日报",
        "target": d,
        "asof": asof.isoformat(),
        "files": [f.name for f in files] + [f"调研与互动/{f.name}" for f in research],
        "kinds": rows,
        "gaps": gaps,
    }


def render(res: dict) -> str:
    out = []
    out.append(f"== ingest 盘料：{res['mode']} {res['target']}（截至 {res['asof']}）==")
    out.append("")
    if res["mode"] == "行业":
        c = res["companies"]
        out.append(f"公司档案：{c['files']} 篇  {c['sample']}")
        deep = res["industry_deep"]
        out.append(f"行业深读：{'✅' if deep['exists'] else '❌'} {deep['path']}（{deep['kb']} KB，{deep['updated']}）")
        out.append(f"排行明细命中：{'✅' if res['rank_file_hit'] else '❌'}    景气总览命中：{'✅' if res['prosperity_hit'] else '❌'}")
        rp = res.get("industry_research_page") or {}
        out.append(f"行业产业研究页：{'✅ ' + str(rp.get('kb')) + ' KB' if rp.get('exists') else '❌ 未归置'}")
        w = res["wiki_synthesis"]
        out.append(f"wiki 综合页：{'✅' if w['exists'] else '❌ 尚未创建'}  status={w['status']} updated={w['updated']}")
        out.append("")
        out.append("近 N 个工作日日报覆盖：")
        for k, v in res["daily"].items():
            miss = v["missing"]
            line = f"  {k:<10} {v['days']:>2} 天" + (f" | 缺 {len(miss)} 天：{', '.join(miss[:5])}{'…' if len(miss) > 5 else ''}" if miss else " | ✅ 齐")
            if k == "调研与互动" and res.get("research_latest") and res["research_latest"] < res["asof"]:
                line += f"（最新一份 {res['research_latest']}）"
            out.append(line)
        if not res.get("research_daily", True):
            out.append("  调研与互动  台账型目录（00_总览 / 01_台账 …），无按日文件，不按日核算")
        out.append("")
        out.append("必答 7 问的料：")
        for item in res["q7"]:
            out.append(f"  {item['q']}  ← {item['needs']}")
    elif res["mode"] == "公司":
        cf = res["company_file"]
        out.append(f"公司档案：{'✅ ' + cf['path'] if cf['path'] else '❌ 未找到'}（行业={cf['industry']}，{cf['kb']} KB）")
        out.append(f"wiki 公司页：{res['wiki_entity'] or '❌ 无'}")
        out.append("近期日报命中：")
        for k, v in res["daily_hits"].items():
            out.append(f"  {k}: {v}")
        out.append(f"调研命中：{res['research_hits'] or '无'}")
    else:
        out.append("当日文件：")
        for f in res["files"]:
            out.append(f"  {f}")
        out.append("")
        for r in res["kinds"]:
            out.append(f"  {'✅' if r['exists'] else '❌'} {r['kind']:<12} {r['file']}")

    out.append("")
    if res["gaps"]:
        out.append(f"缺口（{len(res['gaps'])} 项）：")
        for g in res["gaps"]:
            out.append(f"  - {g}")
        out.append("")
        out.append("结论：先补上面的料，或把缺的写进 synthesis 的「数据缺口」小节，再开工。")
    else:
        out.append("结论：关键料齐全，可以开工。")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="ingest 前盘料：看 raw 里有什么、缺什么（不联网）")
    ap.add_argument("mode", choices=["行业", "公司", "日报"])
    ap.add_argument("target")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--asof", default=date.today().isoformat())
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        asof = datetime.strptime(args.asof, "%Y-%m-%d").date()
    except ValueError:
        raise SystemExit(f"--asof 格式应为 YYYY-MM-DD：{args.asof}")

    if args.mode == "行业":
        res = report_industry(args.target, asof, args.days)
    elif args.mode == "公司":
        res = report_company(args.target, asof, args.days)
    else:
        res = report_daily(args.target, asof, args.days)

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(render(res))
    return 1 if res["gaps"] else 0


if __name__ == "__main__":
    sys.exit(main())
