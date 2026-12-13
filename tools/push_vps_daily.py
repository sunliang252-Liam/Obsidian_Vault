# -*- coding: utf-8 -*-
"""push_vps_daily.py — 把本机 WSL PG16 的行情增量推到 VPS 的 PG15。

背景：Tushare 只放行境内 IP，美国 VPS 直连 api.tushare.pro 一律超时
（TCP 就被掐，不是 token 问题），所以 VPS 自己再也拉不到数据。
本机（国内 IP）能拉，因此改为「本机拉 → 推 VPS」。

流程（幂等：先按日期删再 COPY）：
    1. WSL 里以 postgres 身份执行 \\copy，导出最近 N 天 CSV 到 .tmp/vps_push/
    2. scp 到 VPS /tmp/vps_push/
    3. VPS 上在一个事务里 delete 同区间 + COPY 导入
    4. 打印导入后各表最新交易日与行数

用法：
    python tools/push_vps_daily.py                # 默认近 20 天
    python tools/push_vps_daily.py --days 60
    python tools/push_vps_daily.py --dry-run      # 只导出+传输，不写库
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / ".tmp" / "vps_push"
WSL_STAGE = "/mnt/d/Workspace/Obsidian_Vault/.tmp/vps_push"
SSH_HOST = "vps"          # ~/.ssh/config 里的别名（走 IPv6）
REMOTE_STAGE = "/tmp/vps_push"

# (表名, trade_date 类型, 排序键)
#   text → trade_date 是 'yyyymmdd' 字符串
#   ts   → timestamp / date 类型，用 ISO 日期比较
TABLES = [
    ("stock_daily_hist", "text", "ts_code"),
    ("adj_factor", "text", "ts_code"),
    ("stk_limit", "text", "ts_code"),
    ("stk_daily_basic", "ts", "ts_code"),
    ("stock_top_list", "text", "ts_code"),   # 龙虎榜个股
    ("stock_top_inst", "text", "ts_code"),   # 龙虎榜机构/营业部
    ("hk_daily_futu", "ts", "code"),         # 港股日线
]


def sh(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def cutoff_expr(days: int, kind: str) -> str:
    d = date.today() - timedelta(days=days)
    return d.strftime("%Y%m%d") if kind == "text" else d.isoformat()


def dump(days: int) -> dict[str, int]:
    """在 WSL 里用 psql -f 执行 \\copy（避免多层 shell 引号）。"""
    STAGE.mkdir(parents=True, exist_ok=True)
    sql = []
    for tbl, kind, order in TABLES:
        cut = cutoff_expr(days, kind)
        sql.append(
            f"\\copy (select * from {tbl} where trade_date >= '{cut}' "
            f"order by trade_date, {order}) "
            f"to '{WSL_STAGE}/{tbl}.csv' with csv header"
        )
    sql_path = STAGE / "dump_runtime.sql"
    sql_path.write_text("\n".join(sql) + "\n", encoding="utf-8", newline="\n")

    remote_cmd = f'cd /tmp && su postgres -c "psql -d fintech_db -f {WSL_STAGE}/dump_runtime.sql"'
    r = sh(["wsl.exe", "-d", "Ubuntu", "-u", "root", "-e", "bash", "-lc", remote_cmd])
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0 or "ERROR" in out:
        print(out[-1500:])
        raise SystemExit(f"导出失败（exit {r.returncode}）")
    counts = [int(m.group(1)) for m in re.finditer(r"COPY (\d+)", out)]
    return {TABLES[i][0]: counts[i] if i < len(counts) else 0 for i in range(len(TABLES))}


def upload() -> None:
    r = sh(["ssh", "-o", "BatchMode=yes", SSH_HOST, f"mkdir -p {REMOTE_STAGE}"], 120)
    if r.returncode != 0:
        raise SystemExit(f"VPS 目录创建失败: {r.stderr[:300]}")
    for tbl, _, _ in TABLES:
        src = STAGE / f"{tbl}.csv"
        r = sh(["scp", "-o", "BatchMode=yes", "-q", str(src),
                f"{SSH_HOST}:{REMOTE_STAGE}/"], 900)
        if r.returncode != 0:
            raise SystemExit(f"上传 {tbl} 失败: {r.stderr[:300]}")


def load(days: int, dry_run: bool) -> str:
    cuts = {t: cutoff_expr(days, k) for t, k, _ in TABLES}
    if dry_run:
        return "（dry-run，未写库）"
    stmts = ["\\set ON_ERROR_STOP on", "begin;"]
    for tbl, _, _ in TABLES:
        stmts.append(f"delete from {tbl} where trade_date >= '{cuts[tbl]}';")
    for tbl, _, _ in TABLES:
        stmts.append(f"\\copy {tbl} from '{REMOTE_STAGE}/{tbl}.csv' with (format csv, header true)")
    stmts.append("commit;")

    parts = []
    for i, (tbl, _, _) in enumerate(TABLES):
        head = "select" if i == 0 else "union all select"
        parts.append(
            f"{head} '{tbl}' as tbl, max(trade_date)::text as latest, "
            f"count(*) filter (where trade_date >= '{cuts[tbl]}') as n from {tbl}"
        )
    stmts.append(" ".join(parts) + ";")

    sql_path = STAGE / "load_runtime.sql"
    sql_path.write_text("\n".join(stmts) + "\n", encoding="utf-8", newline="\n")
    r = sh(["scp", "-o", "BatchMode=yes", "-q", str(sql_path), f"{SSH_HOST}:{REMOTE_STAGE}/"], 120)
    if r.returncode != 0:
        raise SystemExit(f"上传 SQL 失败: {r.stderr[:300]}")
    r = sh(["ssh", "-o", "BatchMode=yes", SSH_HOST,
            f'cd /tmp && su postgres -c "psql -d fintech_db -f {REMOTE_STAGE}/load_runtime.sql"'], 1800)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0 or "ERROR" in out:
        print(out[-2000:])
        raise SystemExit(f"导入失败（exit {r.returncode}）")
    return out[out.find("tbl"):][:1200] if "tbl" in out else out[-800:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=20, help="回溯天数（默认 20）")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    print(f"[1/3] 从本机 PG16 导出近 {a.days} 天 …")
    rows = dump(a.days)
    for t, n in rows.items():
        print(f"      {t:<20} {n:>7} 行")
    print("[2/3] 上传 VPS …")
    upload()
    print("[3/3] VPS 导入（delete + copy，事务内）…")
    print(load(a.days, a.dry_run))
    print("完成。")


if __name__ == "__main__":
    main()
