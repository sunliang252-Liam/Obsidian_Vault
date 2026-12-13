#!/usr/bin/env python3
"""VPS IPv6 入口探活（只认真实 TCP/SSH，不用 ping）。

背景：家宽到 67.216.201.237 的 IPv4 22/80/443 一律被 RST；本机开着 Clash(TUN) 时
ICMP 是本地代答的假通，ping 不能作为结论。所以探活一律用 IPv6 真实 TCP 握手 +
读到 SSH banner，再可选跑一次 `ssh vps true`。

用法：
    python tools/vps_probe.py            # 探活，退出码 0=通 1=不通
    python tools/vps_probe.py --quiet    # 只出退出码（给批处理用）

判定标准（三档）：
    tcp6_ok      能连上 [2607:...::2]:22 并读到 SSH-2.0 banner
    ssh_ok       公钥登录成功（ssh vps 'echo ok'）
    tunnel_ok    远端 `ip -6 addr` 里仍有 2607:8700:5500:750d::2/64（隧道对端还在）
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

V6 = "2607:8700:5500:750d::2"
PORT = 22
HOST_ALIAS = "vps"
LOG = Path(os.path.expanduser("~")) / ".dsh" / "storages" / "vps_probe.log"
CST = timezone(timedelta(hours=8))


def tcp6_banner(timeout: float = 6.0) -> tuple[bool, str]:
    t = time.time()
    try:
        s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((V6, PORT))
        banner = s.recv(128).decode("utf-8", "replace").strip()
        s.close()
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e} ({(time.time()-t)*1000:.0f}ms)"
    ms = (time.time() - t) * 1000
    if not banner.startswith("SSH-"):
        return False, f"连上了但没收到 SSH banner：{banner[:40]!r} ({ms:.0f}ms)"
    return True, f"{banner.split('-')[1] if '-' in banner else banner} {ms:.0f}ms"


def run_ssh(cmd: str, timeout: int = 25) -> tuple[bool, str]:
    try:
        r = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
             "-o", "AddressFamily=inet6", HOST_ALIAS, cmd],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"ssh 超时 {timeout}s"
    if r.returncode != 0:
        return False, (r.stderr or "").strip()[:200] or f"exit {r.returncode}"
    return True, r.stdout.strip()[:200]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true", help="只通过退出码表达结果")
    args = ap.parse_args()

    res: dict[str, object] = {
        "ts": datetime.now(CST).strftime("%Y-%m-%dT%H:%M:%S"),
        "target": f"[{V6}]:{PORT}",
    }

    tcp_ok, tcp_msg = tcp6_banner()
    res["tcp6_ok"] = tcp_ok
    res["tcp6"] = tcp_msg

    ssh_ok = False
    tunnel_ok = False
    if tcp_ok:
        ssh_ok, ssh_msg = run_ssh("echo ok")
        res["ssh_ok"] = ssh_ok
        res["ssh"] = ssh_msg
        if ssh_ok:
            tunnel_ok, tun_msg = run_ssh(f"ip -6 addr show scope global | grep -c '{V6}/64'")
            tunnel_ok = tunnel_ok and tun_msg.strip().endswith("1")
            res["tunnel_ok"] = tunnel_ok
    else:
        res["ssh_ok"] = False
        res["tunnel_ok"] = False

    ok = bool(tcp_ok and ssh_ok)
    res["ok"] = ok

    line = json.dumps(res, ensure_ascii=False)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass

    if not args.quiet:
        print(line)
        if not ok:
            print("排查：① VPS 已开机？② 隧道对端 45.32.66.87 是否存活？"
                  "③ 远端 `/etc/init.d/ipv6net status`；④ 面板是否换了 v6 地址。",
                  file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
