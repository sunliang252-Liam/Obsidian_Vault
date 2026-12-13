#!/usr/bin/env python3
"""把 REALITY 档案的端口从 8444 改成 443（服务端已挪到 443）。"""
import json
import os
import shutil
import sqlite3
import time

BASE = r"F:/360Downloads/Software/v2rayN/v2rayN-windows-64/v2rayN-windows-64/guiConfigs"
DB = os.path.join(BASE, "guiNDB.db")
STAMP = time.strftime("%Y%m%d%H%M%S")

shutil.copy2(DB, f"{DB}.bak-{STAMP}")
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
