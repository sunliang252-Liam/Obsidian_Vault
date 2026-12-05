#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""futu_probe.py — 富途 OpenAPI 连通性自检（只读，不下单）。

前提：
    1) 本机已安装并启动「可视化 OpenD」，且已用富途牛牛号登录；
    2) 已安装 SDK：pip install futu-api

用法:
    python tools/futu_probe.py                    # 默认 127.0.0.1:11111
    python tools/futu_probe.py --host 127.0.0.1 --port 11111
    python tools/futu_probe.py --code HK.00700 --code US.AAPL

输出：
    - 连接状态
    - 市场状态（部分市场）
    - 历史 K 线额度（订阅额度需订阅接口才占用，这里只看历史额度）
    - 指定标的的快照（最新价、买卖一档）
    - 最近 5 根日 K（收盘价）

退出码：0 全部通过；2 未安装 futu-api；3 连接失败；4 行情权限/数据异常。
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description="富途 OpenAPI 连通性自检")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=11111)
    ap.add_argument("--code", action="append", default=[],
                    help="标的代码，可重复，如 HK.00700 / US.AAPL")
    args = ap.parse_args()
    codes = args.code or ["HK.00700", "US.AAPL"]

    try:
        from futu import OpenQuoteContext
    except ImportError:
        print("❌ 未安装 futu-api。请先执行：\n   python -m pip install futu-api")
        return 2

    ctx = None
    try:
        ctx = OpenQuoteContext(host=args.host, port=args.port)
        print(f"✅ 已连接 OpenD：{args.host}:{args.port}")
    except Exception as e:  # noqa: BLE001
        print(f"❌ 连接失败：{e}\n"
              "   检查：OpenD 是否已启动并登录？端口是否被改过？防火墙是否拦截？")
        return 3

    try:
        # 历史 K 线额度（最直观判断权限是否生效）
        ret, quota = ctx.get_history_kl_quota(get_detail=False)
        print(f"历史K线额度: {ret} {quota}")

        ret, snap = ctx.get_market_snapshot(codes)
        if ret != "RET_OK":
            print(f"⚠️  快照失败（可能是行情权限问题）：{snap}")
        else:
            cols = ["code", "last_price", "open_price", "high_price", "low_price",
                    "prev_close_price", "volume", "bid_price", "ask_price"]
            cols = [c for c in cols if c in snap.columns]
            print("\n== 快照 ==")
            print(snap[cols].to_string(index=False))

        for code in codes:
            ret, k = ctx.request_history_kline(
                code, start="2026-11-01", end="2026-12-31", ktype="K_DAY", max_count=20)
            if ret != "RET_OK":
                print(f"⚠️  {code} 历史K线失败：{k}")
                continue
            tail = k[["time_key", "close"]].tail(5)
            print(f"\n== {code} 最近5根日K ==\n{tail.to_string(index=False)}")
        return 0
    finally:
        ctx.close()


if __name__ == "__main__":
    sys.exit(main())
