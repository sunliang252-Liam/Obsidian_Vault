#!/usr/bin/env python3
"""v2rayN 安全重启：先关系统代理再杀进程，起来后自动恢复，避免"杀掉代理 = 全机断网"。

背景：系统代理 ProxyEnable=1 / ProxyServer=127.0.0.1:10808 时，taskkill /F 会跳过
v2rayN 自己的"清除系统代理"清理，注册表仍指向已死端口，所有程序瞬间失联。
本脚本把顺序改成：关代理 → 停进程 →（可选钩子，如改 guiNDB）→ 起进程 → 等端口 →
探测可用 → 恢复代理。中途任何一步失败，都会把系统代理留成"关闭"，保证你有网。

用法：
    python tools/v2ray_safe_restart.py --exe "F:\\...\\v2rayN.exe"
    python tools/v2ray_safe_restart.py --exe "..." --hook "python tools/v2ray_edit_v6.py"
    python tools/v2ray_safe_restart.py --status          # 只看状态，不动任何东西
    python tools/v2ray_safe_restart.py --proxy-off       # 只关系统代理（应急）
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time

PORT = 10808
REG = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings"
CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008


def sh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def set_proxy(enabled: bool, server: str = f"127.0.0.1:{PORT}") -> None:
    sh("reg", "add", REG, "/v", "ProxyEnable", "/t", "REG_DWORD", "/d", "1" if enabled else "0", "/f")
    if enabled:
        sh("reg", "add", REG, "/v", "ProxyServer", "/t", "REG_SZ", "/d", server, "/f")


def get_proxy() -> tuple[int, str]:
    r = sh("reg", "query", REG, "/v", "ProxyEnable")
    en = 1 if "0x1" in r.stdout else 0
    r2 = sh("reg", "query", REG, "/v", "ProxyServer")
    srv = ""
    for line in r2.stdout.splitlines():
        if "ProxyServer" in line:
            srv = line.split("REG_SZ")[-1].strip()
    return en, srv


def port_open(port: int = PORT, host: str = "127.0.0.1", timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_port(seconds: int = 45) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if port_open():
            return True
        time.sleep(1)
    return False


def probe(url: str, timeout: int = 20) -> str:
    r = subprocess.run(
        ["curl", "-s", "-o", os.devnull, "-w", "%{http_code}", "--max-time", str(timeout),
         "--socks5-hostname", f"127.0.0.1:{PORT}", url],
        capture_output=True, text=True, timeout=timeout + 10,
    )
    return (r.stdout or "").strip() or "000"


def kill() -> None:
    for name in ("v2rayN.exe", "xray.exe"):
        sh("taskkill", "/F", "/IM", name)


def start(exe: str) -> None:
    subprocess.Popen([exe], cwd=os.path.dirname(exe),
                     creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", help="v2rayN.exe 的绝对路径")
    ap.add_argument("--hook", help="停进程之后、启动之前要执行的命令（如改配置）")
    ap.add_argument("--status", action="store_true", help="只报告状态")
    ap.add_argument("--proxy-off", action="store_true", help="只关闭系统代理")
    ap.add_argument("--wait", type=int, default=45, help="等待代理端口就绪的秒数")
    a = ap.parse_args()

    en, srv = get_proxy()
    if a.proxy_off:
        set_proxy(False)
        print(json.dumps({"action": "proxy_off", "was": {"enable": en, "server": srv}}, ensure_ascii=False))
        return 0

    if a.status:
        print(json.dumps({
            "system_proxy": {"enable": en, "server": srv},
            "port_10808": port_open(),
            "google": probe("https://www.google.com") if port_open() else "n/a",
            "egress": subprocess.run(["curl", "-s", "--max-time", "12", "--socks5-hostname",
                                      f"127.0.0.1:{PORT}", "https://api.ipify.org"],
                                     capture_output=True, text=True).stdout.strip() if port_open() else "n/a",
            "v2rayN_running": bool(sh("tasklist", "/FI", "IMAGENAME eq v2rayN.exe").stdout.count("v2rayN.exe")),
        }, ensure_ascii=False, indent=1))
        return 0

    if not a.exe or not os.path.exists(a.exe):
        print(json.dumps({"error": "需要 --exe 指向真实的 v2rayN.exe", "given": a.exe}, ensure_ascii=False))
        return 2

    report: dict[str, object] = {"exe": a.exe, "was": {"enable": en, "server": srv}}

    # 1) 先关系统代理：这一步做了，后面哪怕起不来也不会断网
    set_proxy(False)
    report["step1_proxy_off"] = True

    # 2) 停进程
    kill()
    time.sleep(1.5)
    report["step2_killed"] = not port_open()

    # 3) 钩子（改 guiNDB / 规则 / IndexId 等）
    if a.hook:
        r = subprocess.run(a.hook, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
        report["hook"] = {"exit": r.returncode, "out": (r.stdout or "").strip()[-1500:]}
        if r.returncode != 0:
            report["hook_tail"] = (r.stderr or "").strip()[-500:]
            print(json.dumps(report, ensure_ascii=False, indent=1))
            print("钩子失败，系统代理保持关闭（你现在能上网，代理节点未切换）", file=sys.stderr)
            return 3

    # 4) 启动并等端口
    start(a.exe)
    ok = wait_port(a.wait)
    report["step4_port_up"] = ok
    if not ok:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        print("v2rayN 未能在 45s 内起监听，系统代理保持关闭（不影响上网）", file=sys.stderr)
        return 4

    # 5) 恢复系统代理并验证
    time.sleep(2)
    set_proxy(True)
    report["step5_proxy_on"] = get_proxy()[0] == 1
    report["verify"] = {
        "egress": subprocess.run(["curl", "-s", "--max-time", "15", "--socks5-hostname",
                                  f"127.0.0.1:{PORT}", "https://api.ipify.org"],
                                 capture_output=True, text=True).stdout.strip(),
        "google": probe("https://www.google.com"),
        "waditu": probe("http://api.waditu.com/dataapi/trade_cal"),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
