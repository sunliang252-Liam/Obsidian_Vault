#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_company_3y_all.py — 全量给公司档案页前置「三年财务」区块（分批/断点续跑）。

分批策略:
    - 按申万一级行业分组推进，内部按二级、代码排序；
    - 每 25 家落盘一次进度（wiki/_data/company_3y_progress.json）与链接缓存；
    - 中断后重跑会跳过已完成公司（--force 可强制重写）；
    - 链接抓取失败不阻断：该年份表头只显示年份，进入 failures 清单，可后续重跑。

用法:
    python tools/run_company_3y_all.py --limit 5      # 小批试跑
    python tools/run_company_3y_all.py                # 全量（可反复跑续传）
    python tools/run_company_3y_all.py --force        # 全部重写
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import company_3y_section as c3  # noqa: E402

DATA = c3.DATA
PROGRESS = ROOT / "wiki" / "_data" / "company_3y_progress.json"


def load_json(p: Path, default):
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def save_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 家（试跑用）")
    ap.add_argument("--force", action="store_true", help="忽略进度，重写全部")
    ap.add_argument("--sleep", type=float, default=0.18, help="每家公司间隔秒数")
    args = ap.parse_args()

    data = json.loads(DATA.read_text(encoding="utf-8"))
    comps = data["companies"]
    comps.sort(key=lambda c: (c.get("l1") or "~", c.get("l2") or "~", c["ts_code"]))

    prog = load_json(PROGRESS, {"done": [], "failed": {}, "updated": None})
    done = set() if args.force else set(prog.get("done") or [])
    failed = {} if args.force else dict(prog.get("failed") or {})
    links_cache = c3.load_link_cache()

    todo = [c for c in comps if c["ts_code"] not in done]
    if args.limit:
        todo = todo[: args.limit]

    total = len(todo)
    print(f"[all] 待处理 {total} 家（已完成 {len(done)}），按一级行业分批推进", file=sys.stderr)
    n_ok = n_skip = n_no = 0
    last_l1 = None
    t0 = time.time()

    for idx, c in enumerate(todo, 1):
        ts = c["ts_code"]
        l1 = c.get("l1") or "未分类"
        if l1 != last_l1:
            print(f"\n== {l1} ==", file=sys.stderr)
            last_l1 = l1
        note = c.get("note")
        path = c3.find_file(note) if note else None
        if not path:
            n_no += 1
            prog.setdefault("failed", {})[ts] = "no_note_or_file"
            continue
        links = links_cache.get(ts)
        if not links or len(links) < len(c3.YEARS):
            for attempt in range(3):
                try:
                    links = c3.fetch_links(ts[:6])
                    break
                except Exception:
                    links = {}
                    time.sleep(0.8 * (attempt + 1))
            links_cache[ts] = links or {}
            if not links:
                failed[ts] = "links_fetch_failed"
        if c.get("history"):
            try:
                text = c3.strip_block(path.read_text(encoding="utf-8"))
                text = c3.insert_front(text, c3.section(c["name"], c["history"], links or {},
                                                        financial=(c.get("l1") in c3.FIN_L1)))
                path.write_text(text, encoding="utf-8")
                n_ok += 1
            except Exception:
                failed[ts] = "write_failed:" + traceback.format_exc(limit=1).strip().splitlines()[-1][:120]
        else:
            n_skip += 1
        done.add(ts)
        time.sleep(args.sleep)

        if idx % 25 == 0 or idx == total:
            prog["done"] = sorted(done)
            prog["failed"] = failed
            prog["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
            save_json(PROGRESS, prog)
            c3.save_link_cache(links_cache)
            rate = idx / max(time.time() - t0, 1e-9)
            eta = (total - idx) / max(rate, 1e-9) / 60
            print(f"[all] {idx}/{total} 写入{n_ok} 无历史{n_skip} 无档案{n_no} "
                  f"失败{len(failed)} | {rate:.2f} 家/秒 | ETA {eta:.0f} 分钟", file=sys.stderr)

    prog["done"] = sorted(done)
    prog["failed"] = failed
    prog["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save_json(PROGRESS, prog)
    c3.save_link_cache(links_cache)
    print(f"[all] 完成：处理 {total}，写入 {n_ok}，无历史 {n_skip}，无档案 {n_no}，失败 {len(failed)}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
