#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""event_tag.py — 公司事件时间线（引擎③：公告 + 调研按公司聚合）。

数据来源：本地 raw/daily 已有产物（公告机会日报 / 盘后 / 调研与互动），不联网。
规则来源：tools/config/event_rules.yaml（关键词分类，可维护）。

用法:
    python tools/event_tag.py --code 600519 --days 30
    python tools/event_tag.py --name 贵州茅台 --days 60 --out raw/daily/2026-11-29_事件_600519.md

输出：日期倒序的时间线 + 分类统计 + 数据缺口。
红线: 只记录事实与日期，不做利好/利空判断；规则无法判定的进「待分类」。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DAILY = ROOT / "raw" / "daily"
RESEARCH = DAILY / "调研与互动"
RULES = HERE / "config" / "event_rules.yaml"


def parse_rules(path: Path) -> dict:
    """极简 YAML 解析：只支持 categories: 类别 -> [关键词] 的两层结构。"""
    cats, cur = {}, None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            continue
        stripped = line.strip()
        if stripped.endswith(":") and not stripped.startswith("-"):
            cur = stripped[:-1].strip()
            cats[cur] = []
        elif stripped.startswith("- ") and cur:
            cats[cur].append(stripped[2:].strip().strip('"').strip("'"))
    return cats


def classify(text: str, cats: dict) -> tuple[str, list[str]]:
    hits = []
    for cat, kws in cats.items():
        for kw in kws:
            if kw and kw in text:
                return cat, [kw]
    return "待分类", hits


def target_files(days: int, asof: date) -> list[Path]:
    cutoff = asof - timedelta(days=days)
    files = []
    for p in list(DAILY.glob("*.md")) + list(RESEARCH.glob("*.md") if RESEARCH.is_dir() else []):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})_", p.name)
        if not m:
            continue
        try:
            d = date.fromisoformat(m.group(1))
        except ValueError:
            continue
        if cutoff <= d <= asof:
            files.append(p)
    return sorted(files)


def collect(files: list[Path], code: str, name: str, cats: dict) -> list[dict]:
    events = []
    for p in files:
        day = p.name[:10]
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith(("|", ">", "#", "```")):
                continue
            if code not in line and (not name or name not in line):
                continue
            text = line.strip(" -*\t")
            if len(text) < 8:
                continue
            cat, kw = classify(text, cats)
            # 互动/调研页里的长问答应剔除：只有命中规则才留
            if cat == "待分类" and ("_互动.md" in p.name or "_调研.md" in p.name):
                continue
            events.append({
                "date": day,
                "category": cat,
                "keywords": kw,
                "text": text[:220],
                "source": p.name,
            })
    # 去重：同日同类别同前缀
    seen, out = set(), []
    for e in events:
        key = (e["date"], e["category"], e["text"][:40])
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    return sorted(out, key=lambda x: (x["date"], x["category"]), reverse=True)


def render_md(code: str, name: str, days: int, events: list[dict]) -> str:
    L = [
        "---",
        f"title: 事件时间线 · {name or code}",
        "type: source",
        "doc: event_timeline",
        f"code: {code}",
        f"window: 近 {days} 天",
        "tags: [事件, 公告, 调研]",
        f'sources: ["raw/daily 公告机会日报 / 盘后 / 调研与互动"]',
        "---",
        "",
        f"# 事件时间线 · {(name + ' ') if name else ''}{code}（近 {days} 天）",
        "",
        "> 口径：只从本库 raw/daily 已落盘的公告日报与调研页中抽取，**只记录事实与日期**，不做利好/利空判断。",
        f"> 规则：`tools/config/event_rules.yaml`；未命中规则的记为「待分类」。",
        "",
        "## 分类统计",
        "",
        "| 类别 | 条数 |",
        "|---|---|",
    ]
    c = Counter(e["category"] for e in events)
    for cat, n in c.most_common():
        L.append(f"| {cat} | {n} |")
    L += ["", "## 时间线", "", "| 日期 | 类别 | 摘要 | 来源 |", "|---|---|---|---|"]
    for e in events:
        txt = e["text"].replace("|", "／")
        L.append(f"| {e['date']} | {e['category']} | {txt} | {e['source']} |")
    L += ["", "## 数据缺口", "",
          "- 只覆盖本库 raw/daily 有文件的日期；缺的日期见 `tools/ingest_prep.py`。",
          "- 公告原文/纪要全文在 raw 对应文件里，本页只做摘要索引。",
          ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="公司事件时间线（公告+调研）")
    ap.add_argument("--code", required=True)
    ap.add_argument("--name", default="")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--asof", default=date.today().isoformat())
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    asof = date.fromisoformat(args.asof)
    cats = parse_rules(RULES)
    files = target_files(args.days, asof)
    events = collect(files, args.code, args.name, cats)

    out = json.dumps(events, ensure_ascii=False, indent=1) if args.json else render_md(args.code, args.name, args.days, events)
    print(out)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(out + "\n", encoding="utf-8")
        print(f"\n已写入 {p}（{len(events)} 条事件）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
