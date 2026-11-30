#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wiki_lint.py — 知识库体检：死链 / 孤儿页 / index 覆盖 / frontmatter 完整性。

用法:
    python tools/wiki_lint.py [--strict]

检查项:
    1. dead_link      [[双链]] 指向的页面不存在
    2. orphan        页面没有任何入链
    3. unindexed     页面未被 wiki/index.md 收录
    4. no_frontmatter / missing_key   缺 YAML frontmatter 或缺必需字段
    5. no_source     除 overview 外的页面 sources 为空（正文层必须可溯源）
    6. bare_link     raw/ 根目录页面里的 wikilink（raw 应只读，不参与双链）

本库差异：
    1. raw/companies/ 与 raw/daily/ 的正文天然含 [[公司名]] 双链（互为同业索引），
       属既定设计，故 bare_link 只扫 raw/ 根目录，不下钻这两个子目录。
    2. wiki 页会刻意引用 raw 层档案与库外待迁移的行业深读（如 [[600919_SH_江苏银行]]、
       [[2026-11-02_公告机会日报]]），故 dead_link 的解析范围是**全库 markdown**，
       不只 wiki/；而 orphan / unindexed 仍只针对 wiki 页面。

有问题的项输出清单；--strict 时存在任一问题即返回 1，否则恒返回 0（方便日常跑）。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI = ROOT / "wiki"
INDEX = WIKI / "index.md"

LINK_RE = re.compile(r"!?\[\[([^\]\n]+?)\]\]")
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
REQUIRED_KEYS = ("title", "type", "tags", "created", "updated", "sources", "status")
NAV_PAGES = {"index", "log"}


def norm_target(t: str) -> str:
    t = t.split("|")[0].strip()
    t = t.split("#")[0].strip()
    if t.endswith(".md"):
        t = t[:-3]
    return t.replace("\\", "/").strip("/")


def main() -> int:
    ap = argparse.ArgumentParser(description="vault 知识库体检")
    ap.add_argument("--strict", action="store_true", help="有问题时返回非零退出码")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    pages = sorted(p for p in WIKI.rglob("*.md"))
    if not pages:
        print("wiki/ 下没有任何页面。")
        return 1

    # 解析语料：全库 markdown（排除版本库与备份），因为 wiki 页会引用 raw 与库外目录
    SKIP = (".git", ".obsidian", ".backup_", ".trash", ".tools")
    corpus = [p for p in ROOT.rglob("*.md") if not any(s in p.parts for s in SKIP)]

    by_stem = {}
    by_rel = {}
    for p in corpus:
        by_stem.setdefault(p.stem.lower(), []).append(p)
        by_rel[p.relative_to(ROOT).as_posix().lower()] = p

    def resolve(target: str) -> Path | None:
        t = norm_target(target).lower()
        if t in by_rel:
            return by_rel[t]
        base = t.rsplit("/", 1)[-1]
        hits = by_stem.get(base, [])
        if len(hits) == 1:
            return hits[0]
        if hits:
            # 重名时按优先级取：wiki 页 > raw/companies > raw 其他 > 库外目录
            def rank(p: Path) -> int:
                s = p.relative_to(ROOT).as_posix()
                if s.startswith("wiki/"):
                    return 0
                if s.startswith("raw/companies/"):
                    return 1
                if s.startswith("raw/"):
                    return 2
                return 3
            return sorted(hits, key=rank)[0]
        return None

    inbound = {p: 0 for p in pages}
    dead: list[tuple[Path, str]] = []
    index_links: set[Path] = set()
    problems: dict[str, list[str]] = {k: [] for k in (
        "dead_link", "orphan", "unindexed", "no_frontmatter", "missing_key", "no_source", "bare_link")}

    for p in pages:
        rel = p.relative_to(ROOT).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")

        fm = FM_RE.match(text)
        if not fm:
            problems["no_frontmatter"].append(f"{rel} — 缺少 YAML frontmatter")
            meta = ""
        else:
            meta = fm.group(1)

        keys = set(re.findall(r"^([A-Za-z_][\w-]*)\s*:", meta, re.M))
        for k in REQUIRED_KEYS:
            if k not in keys:
                problems["missing_key"].append(f"{rel} — 缺字段 {k}")

        ptype = re.search(r"^type\s*:\s*(\w+)", meta, re.M)
        ptype = ptype.group(1) if ptype else ""
        if ptype != "overview" and p.name != "index.md":
            src = re.search(r"^sources\s*:\s*(.+)$", meta, re.M)
            if not src or src.group(1).strip() in ("[]", "''", '""', ""):
                problems["no_source"].append(f"{rel} — sources 为空，正文不可溯源")

        for m in LINK_RE.finditer(text):
            target = m.group(1)
            if target.strip() in ("", "^"):
                continue
            hit = resolve(target)
            if hit is None:
                dead.append((p, target))
                problems["dead_link"].append(f"{rel} → [[{target}]]")
            else:
                if hit in inbound:  # 只有 wiki 页面统计入链（raw/库外页不参与）
                    inbound[hit] += 1
                if p == INDEX:
                    index_links.add(hit)

    for p in pages:
        rel = p.relative_to(ROOT).as_posix()
        if p.stem.lower() in NAV_PAGES:
            continue
        if inbound.get(p, 0) == 0:
            problems["orphan"].append(f"{rel} — 没有任何入链")
        if p not in index_links:
            problems["unindexed"].append(f"{rel} — 未被 index.md 收录")

    raw_links = []
    raw_dir = ROOT / "raw"
    if raw_dir.exists():
        for p in sorted(raw_dir.glob("*.md")):
            for m in LINK_RE.finditer(p.read_text(encoding="utf-8", errors="replace")):
                raw_links.append(f"{p.relative_to(ROOT).as_posix()} → [[{m.group(1)}]]")
    problems["bare_link"] = raw_links

    total = sum(len(v) for v in problems.values())
    print("=" * 64)
    print(f"知识库体检  |  页面 {len(pages)} 篇  |  入链合计 {sum(inbound.values())}")
    print("=" * 64)
    labels = {
        "dead_link": "死链",
        "orphan": "孤儿页",
        "unindexed": "index 未收录",
        "no_frontmatter": "缺 frontmatter",
        "missing_key": "缺字段",
        "no_source": "无可溯源来源",
        "bare_link": "raw 根目录出现双链",
    }
    for key, label in labels.items():
        items = problems[key]
        print(f"\n[{label}] {len(items)} 项")
        for it in items:
            print(f"  - {it}")

    print("\n" + "-" * 64)
    if total == 0:
        print("✅ 全部通过：无死链、无孤儿页、index 覆盖完整、frontmatter 齐备。")
    else:
        print(f"⚠️  共 {total} 项待处理。")
    return 1 if (args.strict and total) else 0


if __name__ == "__main__":
    raise SystemExit(main())
