---
title: 变更日志
type: overview
tags: [log]
created: 2026-11-28
updated: 2026-11-28
sources: []
status: active
---

# 变更日志（log.md）

> 只追加，不删改。格式固定为 `## [YYYY-MM-DD] ingest|query|lint | 标题`，
> 便于 `grep "^## \[" wiki/log.md | tail -5` 取最近 5 条。

## [2026-11-28] ingest | 城商行Ⅱ（17 家）
- 原始资料：`raw/companies/城商行Ⅱ/`（17 篇，dossier_updated 2026-10-19/21）；`07_行业研究/行业深读/城商行Ⅱ·深读.md`（数据期 20260630）
- 新增：wiki/sources/2026-09-30-城商行Ⅱ·深读.md
- 新增：wiki/sources/2026-10-21-城商行Ⅱ公司档案集.md
- 新增：wiki/concepts/银行股分析框架.md
- 新增：wiki/syntheses/城商行Ⅱ.md
- 更新：wiki/index.md, wiki/overview.md
- 备注：按 §3.1 七问产出；发现 raw 层一处代码错误（贵阳银行在行业深读里写作 SZ，实为 SH），raw 未改，synthesis 用正确代码

## [2026-11-28] lint | 按 Karpathy LLM Wiki 规范重构后首检
- 工具：tools/wiki_lint.py
- 变更：Schema 上移至根 `AGENTS.md`（原 `agent/AGENTS.md` 并入）；新增 `CLAUDE.md`、`README.md`；wiki 改为 concepts/entities/sources/syntheses/comparisons 五类 + index/log/overview 三件套；新增 `tools/`（wiki_search / wiki_lint）
- 备注：结果见该次运行输出
