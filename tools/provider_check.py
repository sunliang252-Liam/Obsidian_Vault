#!/usr/bin/env python3
"""换节点后的一键自查：出口地区 + 主流模型服务是否可用（地区层面）。

用法：
    python tools/provider_check.py                       # 默认走 v2rayN 的 127.0.0.1:10808
    python tools/provider_check.py --proxy 127.0.0.1:7890
    python tools/provider_check.py --direct              # 不走代理
    python tools/provider_check.py --json                # 只出 JSON

判定口径：
    · 出口地区：ipinfo 的 country 必须在 US 等受支持地区；
    · Gemini：返回 API_KEY_INVALID = 地区已通过（真被地区拦时是 FAILED_PRECONDITION
      "User location is not supported for the API use"）；
    · Claude / OpenAI：401/405 = 端点可达；403 且带 unsupported_country / not available
      in your region 才算地区被拦；403 纯 Cloudflare 挑战记作 bot_check；
    · 网页端（claude.ai / gemini.google.com）403 多为风控，不等于地区受限。
"""
from __future__ import annotations

import argparse
import json
import subprocess

def curl(url: str, proxy: str | None, timeout: int = 15, method: str = "GET",
         headers: list[str] | None = None, body: str | None = None) -> tuple[int, str]:
    args = ["curl", "-s", "-o", "-", "-w", "\n%{http_code}", "--max-time", str(timeout),
            "-X", method, url]
    if proxy:
        args[1:1] = ["--socks5-hostname", proxy]
    if headers:
        for h in headers:
            args += ["-H", h]
    if body:
        args += ["--data", body]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout + 10)
    out = r.stdout or ""
    code = out.rsplit("\n", 1)[-1].strip()
    return (int(code) if code.isdigit() else 0), out.rsplit("\n", 1)[0]


def egress_ip(proxy: str | None, v6: bool) -> str:
    host = "ipv6.icanhazip.com" if v6 else "ipv4.icanhazip.com"
    code, body = curl(f"https://{host}", proxy, timeout=12)
    return body.strip() if code == 200 and body.strip() else ""


def geo(ip: str, proxy: str | None) -> dict:
    if not ip:
        return {}
    code, body = curl(f"https://ipinfo.io/{ip}/json", proxy, timeout=15)
    if code != 200:
        return {}
    try:
        d = json.loads(body)
        return {k: d.get(k) for k in ("country", "city", "org")}
    except json.JSONDecodeError:
        return {}


def gemini(proxy: str | None) -> dict:
    code, body = curl("https://generativelanguage.googleapis.com/v1beta/models?key=dummy",
                      proxy, timeout=15)
    if "API_KEY_INVALID" in body or "API key not valid" in body:
        return {"status": "ok", "detail": "地区校验已通过（只差有效 key）", "http": code}
    if "location is not supported" in body or "FAILED_PRECONDITION" in body:
        return {"status": "region_blocked", "detail": "地区不受支持", "http": code}
    return {"status": f"http_{code}", "detail": body[:120], "http": code}


def anthropic(proxy: str | None) -> dict:
    code, body = curl("https://api.anthropic.com/v1/messages", proxy, timeout=15)
    low = body.lower()
    if "not available in your region" in low or "unsupported_country" in low:
        return {"status": "region_blocked", "detail": "地区不受支持", "http": code}
    if code in (401, 403, 405, 400):
        return {"status": "ok", "detail": f"端点可达（HTTP {code}，只是没带 key）", "http": code}
    return {"status": f"http_{code}", "detail": body[:120], "http": code}


def openai(proxy: str | None) -> dict:
    code, body = curl("https://api.openai.com/v1/models", proxy, timeout=15)
    low = body.lower()
    if "unsupported_country" in low or "not available in your country" in low:
        return {"status": "region_blocked", "detail": "国家/地区不受支持", "http": code}
    if code in (401, 403, 404):
        return {"status": "ok", "detail": f"端点可达（HTTP {code}）", "http": code}
    return {"status": f"http_{code}", "detail": body[:120], "http": code}


def site(url: str, proxy: str | None) -> dict:
    code, _ = curl(url, proxy, timeout=15)
    if code == 200:
        return {"status": "ok", "http": 200}
    if code in (403, 429):
        return {"status": "bot_check", "detail": "风控/人机校验（不等于地区受限）", "http": code}
    return {"status": f"http_{code}", "http": code}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proxy", default="127.0.0.1:10808", help="socks5 host:port")
    ap.add_argument("--direct", action="store_true", help="不走代理")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    a = ap.parse_args()
    proxy = None if a.direct else a.proxy

    v4 = egress_ip(proxy, v6=False)
    v6 = egress_ip(proxy, v6=True)
    primary = v6 or v4
    api_results = {
        "gemini_api": gemini(proxy),
        "claude_api": anthropic(proxy),
        "openai_api": openai(proxy),
    }
    egress = {"v4": v4, "v6": v6, "geo": geo(primary, proxy)}
    report: dict = {
        "proxy": proxy or "direct",
        "egress": egress,
        **api_results,
        "web": {
            "claude.ai": site("https://claude.ai/", proxy),
            "gemini.google.com": site("https://gemini.google.com/", proxy),
            "chatgpt.com": site("https://chatgpt.com/", proxy),
        },
    }
    country = str(egress["geo"].get("country") or "")
    report["ok"] = all(r["status"] == "ok" for r in api_results.values()) and country in {
        "US", "CA", "GB", "JP", "SG", "DE", "AU", "NL"}

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0 if report["ok"] else 1

    print(f"代理: {report['proxy']}")
    g = egress["geo"]
    print(f"出口: v4={v4 or '-'}  v6={v6 or '-'}  "
          f"geo={g.get('country', '?')}/{g.get('city', '?')}  org={g.get('org', '?')}")
    print()
    rows = [("Gemini API", report["gemini_api"]), ("Claude API", report["claude_api"]),
            ("OpenAI API", report["openai_api"])]
    rows += [(k, v) for k, v in report["web"].items()]
    for name, r in rows:
        print(f"  {name:20s} {r['status']:14s} {r.get('detail', '')}")
    print()
    print("结论:", "地区层面可用" if report["ok"] else "有项目不通过，见上表")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
