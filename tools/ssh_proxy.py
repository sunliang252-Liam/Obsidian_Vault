# -*- coding: utf-8 -*-
"""ssh_proxy.py — 供 ssh -o ProxyCommand 使用：经本地 HTTP 代理（CONNECT）连 SSH。

背景：直连 VPS 的 22/18080 被链路黑洞（同段地址全部超时），
但本地 Clash 的 7890（HTTP+SOCKS5 混合端口）可正常穿透。

用法（ssh 会自动把 %h %p 传进来）:
    ssh -o ProxyCommand='python tools/ssh_proxy.py %h %p' root@67.216.201.237

环境变量:
    DSH_PROXY_HOST  默认 127.0.0.1
    DSH_PROXY_PORT  默认 7890
"""
from __future__ import annotations

import os
import socket
import sys
import threading

PROXY_HOST = os.environ.get("DSH_PROXY_HOST", "127.0.0.1")
PROXY_PORT = int(os.environ.get("DSH_PROXY_PORT", "7890"))


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: ssh_proxy.py <host> <port>", file=sys.stderr)
        return 2
    host, port = sys.argv[1], int(sys.argv[2])
    try:
        s = socket.create_connection((PROXY_HOST, PROXY_PORT), timeout=20)
    except OSError as e:
        print(f"proxy connect failed: {e}", file=sys.stderr)
        return 1
    req = (f"CONNECT {host}:{port} HTTP/1.1\r\n"
           f"Host: {host}:{port}\r\n\r\n").encode()
    s.sendall(req)
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = s.recv(1024)
        if not chunk:
            print("proxy closed during CONNECT", file=sys.stderr)
            return 1
        buf += chunk
    head, _, rest = buf.partition(b"\r\n\r\n")
    if b" 200 " not in head.split(b"\r\n", 1)[0]:
        print("proxy refused: " + head.decode("latin-1", "replace")[:200], file=sys.stderr)
        return 1
    s.settimeout(None)
    # CONNECT 应答之后可能已经夹带了服务端首包（SSH banner），必须原样转发
    if rest:
        sys.stdout.buffer.write(rest)
        sys.stdout.buffer.flush()

    def pump(src, dst):
        try:
            while True:
                data = src.read(65536)
                if not data:
                    break
                dst.write(data)
                dst.flush()
        except Exception:
            pass
        finally:
            try:
                dst.close()
            except Exception:
                pass
            try:
                s.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass

    t = threading.Thread(target=pump, args=(s.makefile("rb"), sys.stdout.buffer), daemon=True)
    t.start()
    pump(sys.stdin.buffer, s)
    t.join(timeout=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
