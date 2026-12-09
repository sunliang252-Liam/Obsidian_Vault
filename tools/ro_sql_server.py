#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ro_sql_server.py — 只读 SQL MCP 服务（零第三方依赖，供阿里云/新 VPS 自建）。

背景：原 VPS 的 `/opt/fintech/repo/scripts/ro_sql_server.py` 只存在于那台机器上，
旧机一旦拉不到就无法在新机复刻。本文件是**协议兼容的自建实现**，
与本库 `tools/vps_query.py` 客户端完全对齐：

    POST <base>  Authorization: Bearer <token>   Content-Type: application/json
    {"jsonrpc":"2.0","id":2,"method":"tools/call",
     "params":{"name":"query_sql","arguments":{"sql":"select ..."}}}

返回：
    {"result":{"content":[{"type":"text","text":"{...}"}],
               "structuredContent":{"data":{columns,rows,row_count,truncated,ms}}}}

安全模型（三层）：
    1. 传输：白名单 Bearer Token（sha256 存储，配置里不存明文）
    2. 语句：只允许 SELECT / WITH / SHOW / EXPLAIN，且禁止多语句（分号拦截）
    3. 数据库：每次查询先 `SET ROLE reader`（只读角色）+ `statement_timeout`；
       即使前两层被绕过，PG 侧也只读

其余：单次最多 N 行（默认 1000）、每令牌 2000 次/日 + 30 次/分、逐条审计 JSONL。

用法:
    # 生成令牌（写入配置，打印明文一次）
    sudo python3 ro_sql_server.py token add --person dsh-ingest
    # 前台启动（调试）
    sudo python3 ro_sql_server.py serve --config /etc/ro-sql/config.json
    # 生产：交给 systemd（见 ro-sql.service）
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEFAULT_CONFIG = Path("/etc/ro-sql/config.json")
ALLOWED_HEADS = ("SELECT", "WITH", "SHOW", "EXPLAIN")
HEAD_RE = re.compile(r"^\s*\(*\s*([A-Za-z]+)")

_cfg: dict = {}
_cfg_path: Path = DEFAULT_CONFIG
_lock = threading.Lock()
_usage: dict[str, dict] = {}   # token_hash -> {"minute": "...", "min_count": n, "day": "...", "day_count": n}


# ---------------------------------------------------------------- 配置/令牌
def load_config(path) -> dict:
    path = Path(path)
    cfg = {
        "db": "fintech_db",
        "host": "0.0.0.0",
        "port": 18080,
        "max_rows": 1000,
        "statement_timeout_ms": 15000,
        "per_min": 30,
        "per_day": 2000,
        "pg_role": "reader",
        "run_as_user": "postgres",
        "audit_log": "/var/log/ro-sql/audit.jsonl",
        "tokens": {},
    }
    if path.exists():
        try:
            cfg.update(json.loads(path.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"配置解析失败 {path}: {e}")
    return cfg


def save_config(path, cfg: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o640)
    except OSError:
        pass


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- SQL 执行
def guard(sql: str) -> str:
    """只读闸门：首关键字白名单 + 禁止多语句。"""
    s = (sql or "").strip()
    if not s:
        raise ValueError("空语句")
    m = HEAD_RE.match(s)
    head = (m.group(1) or "").upper() if m else ""
    if head not in ALLOWED_HEADS:
        raise ValueError(f"只允许只读查询（SELECT/WITH/SHOW/EXPLAIN），拒绝: {head or '?'}")
    body = s.rstrip().rstrip(";")
    if ";" in body:
        raise ValueError("禁止多语句")
    return body


def run_sql(sql: str) -> dict:
    """用 psql 子进程执行（免 psycopg 依赖），强制 SET ROLE reader。"""
    role = _cfg["pg_role"]
    ms = int(_cfg["statement_timeout_ms"])
    stmt = f"SET ROLE {role}; SET statement_timeout = {ms}; {sql}"
    cmd = []
    if _cfg.get("run_as_user"):
        cmd += ["sudo", "-u", _cfg["run_as_user"]]
    cmd += ["psql", "-X", "-q", "--csv", "-v", "ON_ERROR_STOP=1",
            "-d", _cfg["db"], "-c", stmt]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=ms / 1000 + 15)
    ms_elapsed = int((time.time() - t0) * 1000)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout or "psql 失败").strip()[:500])
    text = (p.stdout or "").strip("\n")
    rows: list[list[str]] = []
    cols: list[str] = []
    if text:
        reader = list(csv.reader(io.StringIO(text)))
        if reader:
            cols, rows = reader[0], reader[1:]
    # 数字化（psql CSV 里全是字符串）
    def conv(v: str):
        if v == "":
            return None
        try:
            if re.fullmatch(r"-?\d+", v):
                return int(v)
            if re.fullmatch(r"-?\d*\.\d+", v):
                return float(v)
        except ValueError:
            pass
        return v

    max_rows = int(_cfg["max_rows"])
    truncated = len(rows) > max_rows
    rows = [[conv(v) for v in r] for r in rows[:max_rows]]
    return {"columns": cols, "rows": rows, "row_count": len(rows),
            "truncated": truncated, "ms": ms_elapsed}


# ---------------------------------------------------------------- 鉴权/限额
def check_token(auth_header: str | None) -> str:
    if not auth_header or not auth_header.startswith("Bearer "):
        raise PermissionError("缺少 Bearer Token")
    h = token_hash(auth_header[7:].strip())
    meta = _cfg["tokens"].get(h)
    if not meta:
        raise PermissionError("Token 无效")
    return h


def check_quota(h: str) -> dict:
    now = time.time()
    minute = time.strftime("%Y-%m-%dT%H:%M", time.localtime(now))
    day = date.today().isoformat()
    with _lock:
        u = _usage.setdefault(h, {"minute": minute, "min_count": 0, "day": day, "day_count": 0})
        if u["minute"] != minute:
            u["minute"], u["min_count"] = minute, 0
        if u["day"] != day:
            u["day"], u["day_count"] = day, 0
        if u["min_count"] >= int(_cfg["per_min"]):
            raise PermissionError(f"超过每分钟 {_cfg['per_min']} 次限制")
        if u["day_count"] >= int(_cfg["per_day"]):
            raise PermissionError(f"超过每日 {_cfg['per_day']} 次限制")
        u["min_count"] += 1
        u["day_count"] += 1
        return {"min_used": u["min_count"], "day_used": u["day_count"]}


def audit(entry: dict) -> None:
    path = Path(_cfg.get("audit_log") or "")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------- HTTP/MCP
TOOLS = [{
    "name": "query_sql",
    "description": "在只读角色下执行一条 SELECT/WITH/SHOW/EXPLAIN 语句，返回列与行（最多 max_rows 行）。",
    "inputSchema": {
        "type": "object",
        "properties": {"sql": {"type": "string", "description": "单条只读 SQL"}},
        "required": ["sql"],
    },
}]


class Handler(BaseHTTPRequestHandler):
    server_version = "ro-sql/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 静音 access log，审计走 audit()
        pass

    def _send(self, code: int, payload: dict | None = None) -> None:
        body = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):  # 健康检查/探测一律 405（与旧服务一致）
        self._send(405, {"error": "method not allowed"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            person = None
            h = check_token(self.headers.get("Authorization"))
            person = (_cfg["tokens"].get(h) or {}).get("person", "?")
        except PermissionError as e:
            self._send(401, {"error": str(e)})
            return
        try:
            req = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            self._send(400, {"error": "bad json"})
            return
        rpc_id = req.get("id")
        method = req.get("method") or ""
        params = req.get("params") or {}

        if method.startswith("notifications/"):
            self._send(202)
            return
        if method == "initialize":
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ro-sql", "version": "1.0"}}})
            return
        if method == "ping":
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id, "result": {}})
            return
        if method == "tools/list":
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": TOOLS}})
            return
        if method == "resources/list":
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id, "result": {"resources": []}})
            return
        if method != "tools/call":
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id,
                             "error": {"code": -32601, "message": f"未知方法 {method}"}})
            return

        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "query_sql":
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id,
                             "error": {"code": -32602, "message": f"未知工具 {name}"}})
            return
        try:
            used = check_quota(h)
        except PermissionError as e:
            self._send(429, {"jsonrpc": "2.0", "id": rpc_id,
                             "error": {"code": -32000, "message": str(e)}})
            return
        sql = args.get("sql") or ""
        try:
            data = run_sql(guard(sql))
        except Exception as e:  # noqa: BLE001
            msg = str(e)[:800]
            audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "person": person,
                   "sql": sql[:2000], "ok": False, "error": msg})
            self._send(200, {"jsonrpc": "2.0", "id": rpc_id, "result": {
                "content": [{"type": "text", "text": msg}], "isError": True}})
            return
        audit({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "person": person,
               "sql": sql[:2000], "ok": True, "rows": data["row_count"],
               "ms": data["ms"], **used})
        text = json.dumps(data, ensure_ascii=False)
        self._send(200, {"jsonrpc": "2.0", "id": rpc_id, "result": {
            "content": [{"type": "text", "text": text}],
            "structuredContent": {"data": data},
            "isError": False}})


# ---------------------------------------------------------------- CLI
def cmd_token_add(args) -> int:
    cfg = load_config(args.config)
    token = secrets.token_urlsafe(32)
    cfg["tokens"][token_hash(token)] = {
        "person": args.person,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_config(args.config, cfg)
    print(f"person : {args.person}")
    print(f"token  : {token}")
    print(f"配置已写入: {args.config}（只存 sha256，明文只显示这一次）")
    return 0


def cmd_token_list(args) -> int:
    cfg = load_config(args.config)
    for h, meta in cfg.get("tokens", {}).items():
        print(f"{meta.get('person','?'):20s} {h[:16]}…  {meta.get('created','')}")
    return 0


def cmd_serve(args) -> int:
    global _cfg, _cfg_path
    _cfg_path = args.config
    _cfg = load_config(args.config)
    host = args.host or _cfg["host"]
    port = int(args.port or _cfg["port"])
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"ro-sql listening on http://{host}:{port}/mcp  db={_cfg['db']} "
          f"role={_cfg['pg_role']} tokens={len(_cfg['tokens'])}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("bye", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="只读 SQL MCP 服务")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve", help="启动 HTTP 服务")
    s.add_argument("--config", default=str(DEFAULT_CONFIG))
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.set_defaults(func=cmd_serve)

    t = sub.add_parser("token", help="令牌管理")
    tsub = t.add_subparsers(dest="tcmd", required=True)
    ta = tsub.add_parser("add", help="新增令牌")
    ta.add_argument("--person", required=True)
    ta.add_argument("--config", default=str(DEFAULT_CONFIG))
    ta.set_defaults(func=cmd_token_add)
    tl = tsub.add_parser("list", help="列出令牌（脱敏）")
    tl.add_argument("--config", default=str(DEFAULT_CONFIG))
    tl.set_defaults(func=cmd_token_list)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
