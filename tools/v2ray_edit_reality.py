#!/usr/bin/env python3
"""在真实在跑的 v2rayN（F:）里加 REALITY 节点并设为活动档案。

节点：VLESS + REALITY（伪装 www.apple.com）→ [2607:8700:5500:750d::2]:8444
必须在 v2rayN 停着时跑（由 v2ray_safe_restart.py 的 --hook 调用）。
"""
from __future__ import annotations

import json
import os
import random
import shutil
import sqlite3
import sys
import time

BASE = r"F:/360Downloads/Software/v2rayN/v2rayN-windows-64/v2rayN-windows-64/guiConfigs"
DB = os.path.join(BASE, "guiNDB.db")
CFG = os.path.join(BASE, "guiNConfig.json")
REMARK = "VPS-US-v6-REALITY"
V6 = "2607:8700:5500:750d::2"
UUID = "420897c4-3e6b-4678-b58c-00d5ce2e1e18"
PBK = "7MtBm_b82eDsmxVnjV6Rg4_MWrby_TWxs21NA5BjD2U"
SID = "a1b2c3d4e5f6a7b8"
SNI = "www.apple.com"
STAMP = time.strftime("%Y%m%d%H%M%S")


def main() -> int:
    shutil.copy2(DB, f"{DB}.bak-{STAMP}")
    shutil.copy2(CFG, f"{CFG}.bak-{STAMP}")

    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    base = dict(next(iter(db.execute("select * from ProfileItem"))))
    row = dict(base)
    row.update({
        "Remarks": REMARK,
        "Address": V6,
        "Port": 8444,
        "Password": UUID,
        "Network": "tcp",
        "StreamSecurity": "reality",
        "Sni": SNI,
        "Fingerprint": "chrome",
        "PublicKey": PBK,
        "ShortId": SID,
        "SpiderX": "/",
        "Alpn": "",
        "AllowInsecure": "",
        "Flow": None,
        "ProtoExtra": json.dumps({"Flow": "", "VlessEncryption": "none"}, ensure_ascii=False),
    })

    exist = db.execute("select IndexId from ProfileItem where Remarks=?", (REMARK,)).fetchone()
    if exist:
        new_id = str(exist["IndexId"])
        sets = ",".join(f'"{k}"=?' for k in row if k != "IndexId")
        db.execute(f"update ProfileItem set {sets} where IndexId=?",
                   [v for k, v in row.items() if k != "IndexId"] + [new_id])
        print(f"更新已有 REALITY 档案 {new_id}")
    else:
        new_id = str(random.randint(5_000_000_000_000_000_000, 5_900_000_000_000_000_000))
        row["IndexId"] = new_id
        cols = ",".join(f'"{k}"' for k in row)
        ph = ",".join("?" for _ in row)
        db.execute(f"insert into ProfileItem ({cols}) values ({ph})", list(row.values()))
        print(f"新增 REALITY 档案 {REMARK} -> [{V6}]:8444 (sni={SNI})")
    db.commit()
    db.close()

    raw = open(CFG, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    cfg = json.loads(raw.decode("utf-8-sig"))
    cfg["IndexId"] = new_id if isinstance(cfg.get("IndexId"), str) else int(new_id)
    with open(CFG, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    print(f"活动档案 -> {new_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
