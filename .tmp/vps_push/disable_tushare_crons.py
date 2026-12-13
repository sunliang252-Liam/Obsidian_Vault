#!/usr/bin/env python3
"""注释掉 VPS 上所有依赖 Tushare 的 cron（本机连不上 api.tushare.pro）。

保留：ann-daily/run_daily.sh（爬巨潮，正常）、系统自带任务。
做法：把命中的行前面加 "#DISABLED-20261212 " 前缀，原样保留内容，可随时还原。
"""
import subprocess
import sys
import time

PATTERNS = [
    "sync_daily_basic.py",
    "fintech_data.scheduler",
    "p0_adj_factor",
    "p1_stk_limit",
    "daily_extras.py",
    "daily_mainbz.py",
    "daily_audit_opinion.py",
    "sync_us_stock_data.py",
    "weekly_audit_signals.py",
    "quarterly_auto.py",
    "check_tushare_token.py",
]

cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
if not cur.strip():
    sys.exit("crontab 为空，退出")

bak = f"/root/crontab.bak-{time.strftime('%Y%m%d-%H%M%S')}"
open(bak, "w").write(cur)

out, hit, kept = [], [], []
for line in cur.splitlines():
    s = line.strip()
    if s and not s.startswith("#") and any(p in line for p in PATTERNS):
        out.append("#DISABLED-20261212 " + line)
        hit.append(s[:110])
    else:
        out.append(line)
        if s and not s.startswith("#"):
            kept.append(s[:110])

new = "\n".join(out) + "\n"
r = subprocess.run(["crontab", "-"], input=new, text=True, capture_output=True)
if r.returncode != 0:
    sys.exit(f"写回 crontab 失败: {r.stderr}")

print(f"备份: {bak}")
print(f"已停用 {len(hit)} 条：")
for h in hit:
    print("  -", h)
print(f"保留 {len(kept)} 条：")
for k in kept:
    print("  +", k)
