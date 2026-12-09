# -*- coding: utf-8 -*-
"""fetch_hk_peers.py — 批量抓三家港股互联网公司的财务/分红/回购/快照（富途单源），输出 JSON。

用法: python tools/fetch_hk_peers.py
输出: .tmp/hk_peers.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
EXE = Path(os.environ["LOCALAPPDATA"]) / "FutuCLI" / "bin" / "futu.exe"
OUT = ROOT / ".tmp" / "hk_peers.json"

COMPANIES = {"HK.00700": "腾讯控股", "HK.09988": "阿里巴巴-W", "HK.03690": "美团-W"}


def call(args: list[str], retries: int = 4) -> dict:
    for k in range(retries):
        p = subprocess.run([str(EXE)] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        txt = (p.stdout or "").strip()
        if txt.startswith("{"):
            try:
                return json.loads(txt)
            except json.JSONDecodeError:
                pass
        time.sleep(2 + k)
    return {}


def financials(code: str, stype: int, pages: int = 3) -> list[dict]:
    rows, next_key = [], None
    for _ in range(pages):
        args = ["financials", code, "--statement-type", str(stype), "--count", "10", "--format", "json"]
        if next_key:
            args += ["--next-key", next_key]
        j = call(args)
        rl = (j.get("data") or {}).get("report_list") or []
        rows.extend(rl)
        pg = j.get("pagination") or {}
        next_key = pg.get("next_key")
        if not pg.get("has_more") or not next_key:
            break
        time.sleep(0.8)
    return rows


def main() -> int:
    out: dict = {}
    for code, name in COMPANIES.items():
        print(f"== {name} {code} ==", flush=True)
        d = {"name": name, "code": code}
        d["income"] = financials(code, 1)
        d["balance"] = financials(code, 2)
        d["cashflow"] = financials(code, 3)
        d["dividends"] = call(["corporate-actions", code, "--type", "dividends",
                               "--limit", "40", "--format", "json"])
        d["divstat"] = call(["corporate-actions-dividend-statistics", code, "--format", "json"])
        d["buybacks"] = call(["corporate-actions", code, "--type", "buybacks",
                              "--limit", "20", "--format", "json"])
        d["snapshot"] = call(["snapshot", code, "--format", "json"])
        print(f"   income={len(d['income'])} balance={len(d['balance'])} cf={len(d['cashflow'])}", flush=True)
        out[code] = d
        time.sleep(1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("写入", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
