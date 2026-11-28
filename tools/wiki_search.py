#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wiki_search.py — 对 vault 内的 markdown 做轻量 BM25 检索（零依赖，仅标准库）。

用法:
    python tools/wiki_search.py "关键词" [-k 10] [--dir wiki|raw|all]
    python tools/wiki_search.py llm wiki 双链

设计:
    - 中文按「单字 + 相邻二元组」切分，英文/数字按词切分，避免引入分词依赖。
    - BM25(k1=1.2, b=0.75)，对标题和文件名加权。
    - 输出：相对路径、命中行号、命中行原文（截断 160 字符）。
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TITLE_WEIGHT = 2.5
STEM_WEIGHT = 2.0
ASCII_TOKEN = re.compile(r"[a-z0-9_]+")
CJK_CHAR = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).lower()
    tokens: list[str] = ASCII_TOKEN.findall(text)
    for chunk in re.findall(r"[\u4e00-\u9fff]+", text):
        for ch in chunk:
            tokens.append(ch)
        for i in range(len(chunk) - 1):
            tokens.append(chunk[i : i + 2])
    return tokens


def iter_docs(dirs: list[str]):
    for d in dirs:
        base = ROOT / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.md")):
            yield p


def main() -> int:
    ap = argparse.ArgumentParser(description="vault 内 markdown 轻量检索")
    ap.add_argument("query", nargs="+", help="查询词（多个词按空格/参数分隔）")
    ap.add_argument("-k", type=int, default=10, help="返回条数，默认 10")
    ap.add_argument("--dir", default="all", choices=["wiki", "raw", "all"], help="检索范围")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    dirs = ["wiki", "raw"] if args.dir == "all" else [args.dir]
    docs = list(iter_docs(dirs))
    if not docs:
        print("未找到任何 markdown 文件。")
        return 1

    query_tokens = tokenize(" ".join(args.query))
    if not query_tokens:
        print("查询为空。")
        return 1
    qset = sorted(set(query_tokens))

    corpus = []
    for path in docs:
        raw = path.read_text(encoding="utf-8", errors="replace")
        lines = raw.splitlines()
        body = tokenize(raw)
        # 标题加权：文件名 + 首个一级标题
        title = path.stem
        m = re.search(r"^#\s+(.+)$", raw, re.M)
        extra = [title] * 2 + ([m.group(1)] * 2 if m else [])
        body = body + tokenize(" ".join(extra))
        corpus.append({"path": path, "raw": raw, "lines": lines, "tokens": body})

    n_docs = len(corpus)
    avgdl = sum(len(d["tokens"]) for d in corpus) / max(n_docs, 1)
    df = {t: 0 for t in qset}
    for d in corpus:
        seen = set(d["tokens"])
        for t in qset:
            if t in seen:
                df[t] += 1

    scored = []
    for d in corpus:
        tf: dict[str, int] = {}
        for t in d["tokens"]:
            if t in df:
                tf[t] = tf.get(t, 0) + 1
        dl = len(d["tokens"])
        score = 0.0
        for t in qset:
            f = tf.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n_docs - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * (f * 2.2) / (f + 1.2 * (1 - 0.75 + 0.75 * dl / max(avgdl, 1)))
        if score > 0:
            scored.append((score, d))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored:
        print("无匹配结果。")
        return 0

    print(f"查询: {' '.join(args.query)}  |  文档数: {n_docs}  |  命中: {len(scored)}\n")
    for rank, (score, d) in enumerate(scored[: args.k], 1):
        rel = d["path"].relative_to(ROOT).as_posix()
        print(f"[{rank}] {score:6.2f}  {rel}")
        shown = 0
        for lineno, line in enumerate(d["lines"], 1):
            low = tokenize(line)
            if any(t in low for t in qset):
                text = line.strip()
                if len(text) > 160:
                    text = text[:160] + "…"
                print(f"      L{lineno}: {text}")
                shown += 1
                if shown >= 2:
                    break
        if shown == 0:
            print("      （命中来自文件名或标题）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
