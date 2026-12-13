#!/usr/bin/env python3
"""把 REALITY 档案的端口改回 443（服务端 Reality 只在 443 上监听）。"""
import os
import shutil
import sqlite3
import time

BASE = r"F:/360Downloads/Software/v2rayN/v2rayN-windows-64/v2rayN-windows-64/guiConfigs"
DB = os.path.join(BASE, "guiNDB.db")

shutil.copy2(DB, f"{DB}.bak-{time.strftime('%Y%m%d%H%M%S')}")
db = sqlite3.connect(DB)
db.row_factory = sqlite3.Row
rows = list(db.execute("select IndexId,Remarks,Port from ProfileItem where Remarks like '%REALITY%'"))
if not rows:
    raise SystemExit("没找到 REALITY 档案")
for r in rows:
    db.execute("update ProfileItem set Port=443 where IndexId=?", (r["IndexId"],))
    print(f'{r["Remarks"]}: {r["Port"]} -> 443')
db.commit()
db.close()
