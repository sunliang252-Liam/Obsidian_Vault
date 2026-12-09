# -*- coding: utf-8 -*-
"""vps_tunnel.py — 经本地 HTTP 代理（CONNECT）做本地端口转发，绕过直连黑洞。

背景：直连 VPS（67.216.201.237）的 22/18080/5432 全部超时（同段 IP 都不通），
但本机 Clash 的 7890（HTTP+SOCKS5 混合口）能正常穿透。
SSH 的 ProxyCommand 在本机 PowerShell 下不稳，改用常驻本地转发器：
    ssh -p 22022 root@127.0.0.1      # → VPS:22
    http://127.0.0.1:28080/...       # → VPS:18080（ro_sql）

用法:
    python tools/vps_tunnel.py
    python tools/vps_tunnel.py --proxy 127.0.0.1:7890
    python tools/vps_tunnel.py -L 22022:67.216.201.237:22 -L 28080:67.216.201.237:18080

默认映射:
    22022 -> 67.216.201.237:22
    28080 -> 67.216.201.237:18080
    25432 -> 67.216.201.237:5432
"""
from __future__ import annotations

import argparse
import socket
import sys
import threading

DEFAULT_TARGET = "67.216.201.237"
DEFAULT_MAPS = ["22022:22", "28080:18080", "25432:5432"]

# 本机可能存在的代理端口（Clash 7890 / v2rayN-xray 10808/10809 / 其他常见口）。
# 本机代理进程经常被换掉，端口也会变，所以启动和断线时都自动探测。
PROXY_CANDIDATES = [(7890, "clash"), (10808, "xray-socks"), (10809, "xray-http"),
                    (7891, "clash2"), (2080, "v2ray"), (20171, "verge"),
                    (1080, "socks"), (8889, "mihomo")]

_current_proxy: tuple[str, int] | None = None


def probe_proxy(proxy: tuple[str, int], host: str, port: int, timeout: float = 8.0) -> bool:
    """经代理对该目标发一次真实请求，拿到任何 HTTP 应答才算可用。

    注意：只测「TCP+CONNECT 成功」不可靠——部分客户端（xray 等）在节点挂掉时
    依然会接受 CONNECT，随后静默丢弃，因此必须读回服务端响应。
    对 SSH(22) 没有 HTTP 应答，改用 ro-sql 的 :18080 做健康检查。
    """
    try:
        s = connect_via_proxy(proxy, host, port, timeout=timeout)
    except Exception:
        return False
    try:
        s.settimeout(min(timeout, 5.0))  # 节点静默丢包时不能无限等
        s.sendall(b"GET /health HTTP/1.1\r\nHost: 67.216.201.237\r\n"
                  b"Connection: close\r\n\r\n")
        raw = s.recv(64)
        return raw.startswith(b"HTTP/")
    except Exception:
        return False
    finally:
        try:
            s.close()
        except Exception:
            pass


def pick_proxy(preferred: tuple[str, int] | None, host: str, port: int,
               allow_auto: bool) -> tuple[str, int] | None:
    """返回第一个能真正打通 VPS 的代理；没有则 None。"""
    global _current_proxy
    if preferred and probe_proxy(preferred, DEFAULT_TARGET, 18080):
        _current_proxy = preferred
        return preferred
    if not allow_auto:
        return None
    for pport, label in PROXY_CANDIDATES:
        cand = ("127.0.0.1", pport)
        if preferred and cand == preferred:
            continue
        if probe_proxy(cand, DEFAULT_TARGET, 18080):
            print(f"[tunnel] 自动选中代理 {cand[0]}:{cand[1]} ({label})", flush=True)
            _current_proxy = cand
            return cand
    return None


def connect_via_proxy(proxy: tuple[str, int], host: str, port: int, timeout: float = 20.0) -> socket.socket:
    s = socket.create_connection(proxy, timeout=timeout)
    req = (f"CONNECT {host}:{port} HTTP/1.1\r\n"
           f"Host: {host}:{port}\r\n\r\n").encode()
    s.sendall(req)
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = s.recv(1024)
        if not chunk:
            raise ConnectionError("proxy closed during CONNECT")
        buf += chunk
    head, _, rest = buf.partition(b"\r\n\r\n")
    if b" 200 " not in head.split(b"\r\n", 1)[0]:
        raise ConnectionError("proxy refused: " + head.decode("latin-1", "replace")[:160])
    if rest:  # 极少见：CONNECT 应答夹带了首包，先塞回去
        s = _PrefixedSocket(s, rest)
    s.settimeout(None)
    return s


class _PrefixedSocket:
    """把 CONNECT 应答后残留的字节当作已读数据。"""

    def __init__(self, sock: socket.socket, prefix: bytes):
        self._sock = sock
        self._prefix = prefix

    def recv(self, n: int) -> bytes:
        if self._prefix:
            out, self._prefix = self._prefix[:n], self._prefix[n:]
            return out
        return self._sock.recv(n)

    def sendall(self, data: bytes) -> None:
        self._sock.sendall(data)

    def shutdown(self, how) -> None:
        try:
            self._sock.shutdown(how)
        except OSError:
            pass

    def settimeout(self, value) -> None:
        self._sock.settimeout(value)

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass


def pipe(a, b) -> None:
    try:
        while True:
            data = a.recv(65536)
            if not data:
                break
            b.sendall(data)
    except OSError:
        pass
    finally:
        try:
            b.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def serve(preferred: tuple[str, int] | None, allow_auto: bool,
          lport: int, host: str, port: int) -> None:
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", lport))
    srv.listen(64)
    print(f"[tunnel] 127.0.0.1:{lport} -> {host}:{port}", flush=True)
    while True:
        cli, _ = srv.accept()
        up = None
        # 先试上次成功的代理，不行就重新探测（代理进程/端口会变）
        if _current_proxy and probe_proxy(_current_proxy, host, port):
            try:
                up = connect_via_proxy(_current_proxy, host, port)
            except Exception:
                up = None
        if up is None:
            picked = pick_proxy(preferred, host, port, allow_auto)
            if picked:
                try:
                    up = connect_via_proxy(picked, host, port)
                except Exception as e:  # noqa: BLE001
                    print(f"[tunnel] connect {host}:{port} via {picked} failed: {e}",
                          file=sys.stderr, flush=True)
            if up is None:
                print(f"[tunnel] 无可用代理，{host}:{port} 暂不可达", file=sys.stderr, flush=True)
                cli.close()
                continue
        threading.Thread(target=pipe, args=(cli, up), daemon=True).start()
        threading.Thread(target=pipe, args=(up, cli), daemon=True).start()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proxy", default="auto",
                    help="代理地址 host:port；auto=自动探测（默认）")
    ap.add_argument("-L", dest="maps", action="append", default=[],
                    help="本地端口:远端主机:远端端口 或 本地端口:远端端口（默认远端主机 67.216.201.237）")
    args = ap.parse_args()
    if args.proxy == "auto":
        preferred, allow_auto = None, True
    else:
        phost, pport = args.proxy.rsplit(":", 1)
        preferred, allow_auto = (phost, int(pport)), False
    maps = args.maps or DEFAULT_MAPS
    specs = []
    for spec in maps:
        parts = spec.split(":")
        if len(parts) == 2:
            lport, rport = int(parts[0]), int(parts[1])
            rhost = DEFAULT_TARGET
        elif len(parts) == 3:
            lport, rhost, rport = int(parts[0]), parts[1], int(parts[2])
        else:
            raise SystemExit("bad -L spec: " + spec)
        specs.append((lport, rhost, rport))
    # 先用第一个映射探一次，选好代理再起监听
    first = specs[0]
    picked = pick_proxy(preferred, first[1], first[2], allow_auto)
    print(f"[tunnel] proxy = {picked if picked else '未找到可用代理（会随连接重试）'}", flush=True)
    for lport, rhost, rport in specs:
        threading.Thread(target=serve, args=(preferred, allow_auto, lport, rhost, rport),
                         daemon=True).start()
    print("[tunnel] ready", flush=True)
    threading.Event().wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
