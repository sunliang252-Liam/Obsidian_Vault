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


def serve(proxy: tuple[str, int], lport: int, host: str, port: int) -> None:
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", lport))
    srv.listen(64)
    print(f"[tunnel] 127.0.0.1:{lport} -> {host}:{port} via {proxy[0]}:{proxy[1]}", flush=True)
    while True:
        cli, _ = srv.accept()
        try:
            up = connect_via_proxy(proxy, host, port)
        except Exception as e:  # noqa: BLE001
            print(f"[tunnel] connect {host}:{port} failed: {e}", file=sys.stderr, flush=True)
            cli.close()
            continue
        threading.Thread(target=pipe, args=(cli, up), daemon=True).start()
        threading.Thread(target=pipe, args=(up, cli), daemon=True).start()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proxy", default="127.0.0.1:7890")
    ap.add_argument("-L", dest="maps", action="append", default=[],
                    help="本地端口:远端主机:远端端口 或 本地端口:远端端口（默认远端主机 67.216.201.237）")
    args = ap.parse_args()
    phost, pport = args.proxy.rsplit(":", 1)
    proxy = (phost, int(pport))
    maps = args.maps or DEFAULT_MAPS
    for spec in maps:
        parts = spec.split(":")
        if len(parts) == 2:
            lport, rport = int(parts[0]), int(parts[1])
            rhost = DEFAULT_TARGET
        elif len(parts) == 3:
            lport, rhost, rport = int(parts[0]), parts[1], int(parts[2])
        else:
            raise SystemExit("bad -L spec: " + spec)
        threading.Thread(target=serve, args=(proxy, lport, rhost, rport), daemon=True).start()
    print("[tunnel] ready", flush=True)
    threading.Event().wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
