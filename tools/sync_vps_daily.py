#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync_vps_daily.py — 把 VPS 已生成的公告日报拉回本机并落进 Obsidian。

架构（2026-12-03 起生效）：
    VPS  = 唯一采集方 + 唯一成稿方（cron UTC 13:00 = 北京 21:00）
    本机 = 唯一入库方：拉 md → 转双链落盘 → 补资金/席位/调研互动 → 重建总览
    本机不再运行 refresh.py / --commit（去重账本只有 VPS 一份，
    否则两边 reported.json 各记各的，会互相重复上报或漏报）。

用法:
    python tools/sync_vps_daily.py --vault D:\\Workspace\\Obsidian_Vault
        [--days 14]            # 只考虑最近 N 天的 VPS 日报
        [--dry-run]            # 只列出将要同步的日报，不写盘
        [--force]              # 忽略本地已同步标记，强制重拉
        [--no-market]          # 不补资金异动/龙虎榜/席位画像
        [--no-survey]          # 不补调研与互动
        [--date YYYY-MM-DD]    # 只同步指定日期（补单日时用）

产物:
    <vault>/raw/daily/YYYY-MM-DD_公告机会日报-盘后.md
    <vault>/raw/daily/YYYY-MM-DD_资金异动.md / _龙虎榜明细.md / _席位画像.md（最新同步日）
    <vault>/raw/daily/调研与互动/YYYY-MM-DD_调研.md / _互动.md（最新同步日）
    <vault>/raw/daily/00_情报总览.md

同步状态:
    %USERPROFILE%\\.dsh\\storages\\ann_daily_sync_state.json
    记录每份已同步日报的 VPS mtime，VPS 端重跑且内容更新时会重新拉取。

红线:
    · 拉取失败就如实报失败，不写空页、不编内容；
    · 2026-12-02 及以前的日期已由本机手工补跑，DEFAULT_START 之前不再从 VPS 拉；
    · 本脚本不调用 refresh.py（不在本机采集）。
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
PY = sys.executable
SKILL = HOME / ".dsh" / "skills" / "ann-daily" / "scripts"
SURVEY = HOME / ".dsh" / "skills" / "上市公司历史沿革" / "scripts"
WORK = HOME / "Documents" / "deepseek-harness" / "default-workspace" / "reports" / "ann-daily"
STATE = HOME / ".dsh" / "storages" / "ann_daily_sync_state.json"
VPS_CONF = HOME / ".dsh" / "config" / "vps.txt"
REMOTE_DIR = "/root/ann-daily/reports"
DEFAULT_START = "2026-12-03"
REPORT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-公告机会日报\.md$")
COMPANY_CACHE = SKILL / "data" / "company_index.json"

sys.path.insert(0, str(SKILL))
from to_obsidian import build_index, preserve_note, synth_frontmatter  # noqa: E402

# 「代码 简称」的简称允许字符：不含空白、markdown 星号、竖线、括号与中英文标点
NAME_STOP = r"[^\s*|｜，,、（(<\]:：;；。！!？?]"


def log(msg):
    print(f"[sync] {msg}", file=sys.stderr)


def load_vps():
    cfg = {}
    for line in VPS_CONF.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        cfg[k.strip()] = v.strip()
    if not cfg.get("host") or not cfg.get("user"):
        raise SystemExit("vps.txt 缺少 host/user")
    return cfg


def ssh(cfg, remote_cmd, timeout=90, retries=3):
    """走 IPv6 入口（vps.txt 的 host 已是 v6 字面量），失败重试以扛住家宽抖动。

    2026-12-12 起 IPv4 67.216.201.237:22 一律被 RST，这里强制 AddressFamily=inet6，
    任何一次失败都不会静默返回空串，重试 3 次仍失败就抛错（不写空页）。
    """
    last = ""
    for attempt in range(1, retries + 1):
        args = [
            "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
            "-o", "AddressFamily=inet6", "-o", "ServerAliveInterval=15",
            "-o", "ServerAliveCountMax=3",
            "-o", "StrictHostKeyChecking=no", "-p", str(cfg.get("port", "22")),
            f"{cfg['user']}@{cfg['host']}", remote_cmd,
        ]
        try:
            r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            last = f"超时 {timeout}s"
            r = None
        if r is not None and r.returncode == 0:
            return r.stdout
        if r is not None:
            last = (r.stderr or "").strip()[:300] or f"exit {r.returncode}"
        if attempt < retries:
            log(f"ssh 第 {attempt}/{retries} 次失败（{last}），{attempt * 5}s 后重试；"
                f"确认隧道：python tools/vps_probe.py")
            time.sleep(attempt * 5)
    raise RuntimeError(f"ssh 走 IPv6 失败（{retries} 次）: {last}")


def list_remote(cfg):
    cmd = (
        f"cd {REMOTE_DIR} && for f in *-公告机会日报.md; do "
        "[ -e \"$f\" ] && stat -c '%n|%Y|%s' \"$f\"; done 2>/dev/null"
    )
    items = []
    for line in ssh(cfg, cmd).splitlines():
        line = line.strip()
        if "|" not in line:
            continue
        name, mt, size = line.rsplit("|", 2)
        m = REPORT_RE.match(name)
        if not m:
            continue
        items.append({"date": m.group(1), "name": name, "mtime": int(mt), "size": int(size)})
    items.sort(key=lambda x: x["date"])
    return items


def fetch_text(cfg, remote_name):
    b64 = ssh(cfg, f"base64 '{REMOTE_DIR}/{remote_name}' | tr -d '\\n'")
    return base64.b64decode(b64.encode()).decode("utf-8-sig")


def run(script, *args, timeout=900):
    r = subprocess.run([PY, str(script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    if r.returncode != 0:
        raise RuntimeError(f"{Path(script).name} 退出码 {r.returncode}: {(err or out)[:400]}")
    return out


def linkify_safe(text, files):
    """比 to_obsidian.linkify 更稳：先把 **代码 简称** 成对处理，再处理裸写的「代码 简称」。

    VPS 的 AI 稿会把公司名写成 `**600095 湘财股份**：…`，原正则会把「湘财股份**：撤回…」
    整段吞进链接文本，这里改成先吃加粗对、并让简称在标点处截断。
    """
    hits = 0

    def bold(m):
        nonlocal hits
        code, name = m.group(1), m.group(2).strip()
        tgt = files.get(code)
        if not tgt:
            return m.group(0)
        hits += 1
        return f"**[[{tgt}|{name}]]**"

    text = re.sub(r"\*\*(\d{6})[ \t]+([^*\n]+?)\*\*", bold, text)

    def plain(m):
        nonlocal hits
        code, name = m.group(1), m.group(2)
        tgt = files.get(code)
        if not tgt:
            return m.group(0)
        hits += 1
        return f"[[{tgt}|{name}]]"

    text = re.sub(rf"(?<![\d\[])(\d{{6}})[ \t]+({NAME_STOP}+)", plain, text)
    return text, hits


def write_into_vault(vault: Path, day: str, staged: Path, text: str):
    daily = vault / "raw" / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    out_path = daily / f"{day}_公告机会日报-盘后.md"
    files = build_index(str(vault), str(COMPANY_CACHE))
    body = text
    if not body.lstrip().startswith("---"):
        body = synth_frontmatter(str(staged), body)
    body, hits = linkify_safe(body, files)
    if "[[00_情报总览]]" not in body:
        m = re.search(r"^# .+$", body, re.M)
        if m:
            body = body[:m.start()] + f"{m.group(0)}\n\n← 回 [[00_情报总览]]" + body[m.end():]
    body, kept = preserve_note(str(out_path), body)
    out_path.write_text(body, encoding="utf-8")
    return {"written": str(out_path), "wikilinks": hits, "note_preserved": kept}


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"synced": {}}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", required=True)
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-market", action="store_true")
    ap.add_argument("--no-survey", action="store_true")
    ap.add_argument("--date", help="只同步这一天")
    args = ap.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    vault = Path(args.vault)
    daily = vault / "raw" / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    cfg = load_vps()
    state = load_state()
    synced_map = state.setdefault("synced", {})

    today = date.today()
    floor = args.date or DEFAULT_START
    horizon = (today + timedelta(days=1)).isoformat()
    cutoff = (today - timedelta(days=args.days)).isoformat()

    remote = list_remote(cfg)
    todo = []
    for it in remote:
        d = it["date"]
        if args.date and d != args.date:
            continue
        if d < floor or d < cutoff:
            continue
        if d > horizon:
            continue
        local = daily / f"{d}_公告机会日报-盘后.md"
        prev = synced_map.get(d)
        if not args.force and local.exists() and prev and int(prev.get("mtime", 0)) >= it["mtime"]:
            continue
        if not args.force and local.exists() and not prev and d < DEFAULT_START:
            continue
        todo.append(it)

    result = {"window_checked": [remote[0]["date"], remote[-1]["date"]] if remote else [],
              "todo": [it["date"] for it in todo], "synced": [], "market": None,
              "survey": None, "failures": []}

    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0

    newest = None
    tmpdir = Path(tempfile.mkdtemp(prefix="vps_daily_"))
    for it in todo:
        d = it["date"]
        try:
            text = fetch_text(cfg, it["name"])
            staged = tmpdir / f"{d}-公告机会日报-盘后.md"
            staged.write_text(text, encoding="utf-8")
            info = write_into_vault(vault, d, staged, text)
            synced_map[d] = {"mtime": it["mtime"],
                             "synced_at": datetime.now().isoformat(timespec="seconds"),
                             "written": info["written"]}
            result["synced"].append({"date": d, "vps_mtime": it["mtime"], **info})
            newest = d
            log(f"已同步 {d}")
            save_state(state)
        except Exception as exc:  # noqa: BLE001
            result["failures"].append({"date": d, "stage": "pull", "error": str(exc)[:300]})
            log(f"{d} 同步失败：{exc}")

    if newest and not args.no_market:
        try:
            mdir = WORK / "data" / "market" / newest
            run(SKILL / "tushare_collect.py", "--out", mdir)
            run(SKILL / "market_page.py", "--date", newest, "--market-dir", mdir,
                "--out", WORK / f"{newest}-资金异动.md", "--vault", vault)
            run(vault / "tools" / "seat_game.py", "--date", newest, "--market-dir", mdir,
                "--py", PY)
            result["market"] = newest
        except Exception as exc:  # noqa: BLE001
            result["failures"].append({"date": newest, "stage": "market", "error": str(exc)[:300]})

    if newest and not args.no_survey:
        try:
            run(SURVEY / "scan_irm_survey.py", "--vault", vault, "--date", newest, "--no-minutes")
            result["survey"] = newest
        except Exception as exc:  # noqa: BLE001
            result["failures"].append({"date": newest, "stage": "survey", "error": str(exc)[:300]})

    try:
        run(SKILL / "overview.py", "--vault", vault)
        result["overview"] = True
    except Exception as exc:  # noqa: BLE001
        result["overview"] = False
        result["failures"].append({"date": newest, "stage": "overview", "error": str(exc)[:300]})

    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if not result["failures"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
