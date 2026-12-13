#!/usr/bin/env python3
"""在真实在跑的那份 v2rayN（F:\\360Downloads\\...）里加 VPS 的 IPv6 节点 + Tushare 直连规则。

只做数据层：克隆现有 VLESS 档案，改 Address 为 v6；把两条业务规则塞进当前启用的路由；
把 IndexId 指到新档案。必须在 v2rayN 停着的时候跑（由 v2ray_safe_restart.py 的 --hook 调用）。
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
V6 = "2607:8700:5500:750d::2"
REMARK = "VPS-US-v6-LA"
STAMP = time.strftime("%Y%m%d%H%M%S")


def main() -> int:
    if not os.path.exists(DB):
        print(f"找不到 {DB}", file=sys.stderr)
        return 2

    shutil.copy2(DB, f"{DB}.bak-{STAMP}")
    shutil.copy2(CFG, f"{CFG}.bak-{STAMP}")
    print(f"备份完成 {STAMP}")

    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    rows = list(db.execute("select * from ProfileItem"))
    if not rows:
        print("ProfileItem 为空，无法克隆", file=sys.stderr)
        return 3
    base = dict(rows[0])

    # 1) 新档案：地址换成 v6，其余原样（uuid / 端口 / 传输层）
    exist = db.execute("select IndexId from ProfileItem where Remarks=?", (REMARK,)).fetchone()
    if exist:
        new_id = str(exist["IndexId"])
        print(f"档案已存在，跳过新增（IndexId={new_id}）")
    else:
        new_id = str(random.randint(5_000_000_000_000_000_000, 5_900_000_000_000_000_000))
        row = dict(base)
        row["IndexId"] = new_id
        row["Remarks"] = REMARK
        row["Address"] = V6
        row["Port"] = 8443
        cols = ",".join(f'"{k}"' for k in row)
        ph = ",".join("?" for _ in row)
        db.execute(f"insert into ProfileItem ({cols}) values ({ph})", list(row.values()))
        print(f"新增档案 {REMARK} -> {V6}:8443（uuid 沿用 {base['Password'][:8]}…）")

    # 2) 当前启用的路由里加一条：Tushare 必须直连
    r = db.execute("select Id, RuleSet from RoutingItem where IsActive=1").fetchone()
    rules = json.loads(r["RuleSet"])
    if any("Tushare" in (x.get("Remarks") or "") for x in rules):
        print("Tushare 直连规则已存在，跳过")
    else:
        rules.insert(1, {
            "Id": str(random.randint(5_000_000_000_000_000_000, 5_900_000_000_000_000_000)),
            "OutboundTag": "direct",
            "Domain": ["domain:waditu.com", "domain:tushare.pro", "domain:waditu.cn"],
            "Enabled": True,
            "Remarks": "Tushare 直连（VPS 到 api.waditu.com 不通）",
        })
        db.execute("update RoutingItem set RuleSet=?, RuleNum=? where Id=?",
                   (json.dumps(rules, ensure_ascii=False, indent=1), len(rules), r["Id"]))
        print(f"插入 Tushare 直连规则，共 {len(rules)} 条")
    db.commit()

    # 3) 活动档案指向新节点
    raw = open(CFG, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    cfg = json.loads(raw.decode("utf-8-sig"))
    as_str = isinstance(cfg.get("IndexId"), str)
    cfg["IndexId"] = new_id if as_str else int(new_id)
    with open(CFG, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    print(f"活动档案 IndexId -> {new_id}")

    for x in db.execute("select IndexId, Remarks, Address, Port from ProfileItem"):
        print("  profile:", x["Remarks"], x["Address"], x["Port"])
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
