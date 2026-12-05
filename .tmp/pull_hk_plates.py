# -*- coding: utf-8 -*-
"""通过 futu-cli 拉取港股行业板块与成分股（显式参数 + 分页 + 重试）。"""
import csv
import json
import subprocess
import sys
import time
import os

sys.stdout.reconfigure(encoding="utf-8")
EXE = os.path.join(os.environ["LOCALAPPDATA"], "FutuCLI", "bin", "futu.exe")
OUT = "wiki/_data"


def call(args: list[str], retries: int = 3) -> dict:
    for k in range(retries):
        p = subprocess.run([EXE] + args, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        txt = (p.stdout or "").strip()
        if txt.startswith("{"):
            try:
                return json.loads(txt)
            except json.JSONDecodeError:
                pass
        time.sleep(1.0 * (k + 1))
    return {}


def main() -> int:
    j = call(["plate", "--view", "list", "--market", "HK",
              "--plate-class", "INDUSTRY", "--limit", "500", "--format", "json"])
    plates = (j.get("data") or {}).get("plate_list") or j.get("plate_list") or []
    print("行业板块数:", len(plates))

    plate_rows, stock_rows, failed = [], [], []
    for i, p in enumerate(plates, 1):
        code, name = p["code"], p.get("sc_name") or p.get("plate_name")
        plate_rows.append({"plate_code": code, "plate_name": name,
                           "plate_name_en": p.get("plate_name")})
        nxt, page, total = None, 0, 0
        while True:
            page += 1
            args = ["plate", "--view", "stocks", "--plate-code", code,
                    "--limit", "200", "--format", "json"]
            if nxt:
                args += ["--next-key", nxt]
            jj = call(args)
            data = jj.get("data") or {}
            arr = data.get("stock_list") or jj.get("stock_list") or []
            for s in arr:
                stock_rows.append({"plate_code": code, "plate_name": name,
                                   "stock_code": s.get("code"),
                                   "stock_name": s.get("sc_name"),
                                   "stock_type": s.get("stock_type")})
            total += len(arr)
            nxt = data.get("next_key") or jj.get("next_key")
            if not nxt or page >= 10:
                break
        if total == 0:
            failed.append(code)
        if i % 20 == 0:
            print(f"  {i}/{len(plates)} plates, stocks={len(stock_rows)}")
        time.sleep(0.15)

    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/2026-12-06_港股富途行业板块.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["plate_code", "plate_name", "plate_name_en"])
        w.writeheader()
        w.writerows(plate_rows)
    with open(f"{OUT}/2026-12-06_港股富途行业板块成分.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["plate_code", "plate_name", "stock_code", "stock_name", "stock_type"])
        w.writeheader()
        w.writerows(stock_rows)

    uniq = {r["stock_code"] for r in stock_rows}
    with_stocks = len({r["plate_code"] for r in stock_rows})
    print(f"结果: 板块 {len(plate_rows)} | 成分行 {len(stock_rows)} | 去重股票 {len(uniq)} | 有成分板块 {with_stocks} | 空板块 {len(failed)}")
    if failed:
        print("仍为空:", failed[:10])
    return 0


if __name__ == "__main__":
    sys.exit(main())
