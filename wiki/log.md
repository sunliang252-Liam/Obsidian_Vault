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

## [2026-11-29] ingest | 工业金属（59 家）
- 原始资料：`raw/companies/工业金属/`（59 篇公司档案 + 产业信息层级页，抽读 8 篇：紫金/江铜/洛钼/云铝/神火/罗平锌电/ST利源/闽发铝业）；`07_行业研究/行业深读/工业金属·深读.md`（数据期 20260630）；VPS `industry_profile` / `income_statement` / `stk_daily_basic`
- 新增：wiki/sources/2026-11-29-工业金属·产业信息层级.md
- 新增：wiki/syntheses/工业金属.md
- 更新：wiki/index.md
- 备注：按 §3.1 七问产出；口径冲突四处（`industry_profile` 中位 PE 17.11/PB 1.88 与深读底稿 18.6/2.10 并列不合并；电解铝库存 1,266.4 万吨绝对值失真只采变化率；`cash_quality.py` 返回 87 个代码多于深读 59 家，只用交集；市值/PE/PB 只取前 12 大且 3 家不在 59 家名单内）；铜精矿 TC/RC 未取到，冶炼端吨毛利无法验证，"利润停在矿山"结论靠报表反推

## [2026-11-29] ingest | 电池（97 家）
- 原始资料：`raw/companies/电池/`（97 篇公司档案 + 产业信息层级页，抽读 7 篇）；`07_行业研究/行业深读/电池·深读.md`（数据期 20260630）；VPS `industry_profile` / `income_statement` / `stk_daily_basic`
- 新增：wiki/sources/2026-11-29-电池·产业信息层级.md
- 新增：wiki/syntheses/电池.md
- 更新：wiki/index.md, wiki/overview.md
- 备注：按 §3.1 七问产出；口径冲突三处（指数 PE 15.18 整体法 vs 成分股中位 34.4 vs 深读 40.3，并列不合并；行业净利 747.4 亿中宁德占 57.9%，总量同比不代表个体；ST南都 FCF 为正但 EBITDA 为负，未当作反转证据）；隔膜/铜箔价格序列缺证据，紧平衡判断降级

## [2026-11-29] ingest | 光伏设备（66 家）
- 原始资料：`raw/companies/光伏设备/`（66 篇公司档案 + 产业信息层级页）；`07_行业研究/行业深读/光伏设备·深读.md`（数据期 20260630）；VPS `industry_profile` / `income_statement` / `stk_daily_basic`
- 新增：wiki/sources/2026-09-30-光伏设备·深读.md
- 新增：wiki/sources/2026-11-29-光伏设备·产业信息层级.md
- 新增：wiki/syntheses/光伏设备.md
- 更新：wiki/index.md, wiki/overview.md
- 备注：按 §3.1 七问产出；发现两处口径冲突（`np_yoy +82.6%` 与绝对额 −141 亿矛盾，已按绝对额处理；指数 PB 2.13 与成分股中位 PB 2.65 并列不合并）；组件/玻璃现货序列停更，顺价判断降级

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

## [2026-11-30] query | 航发动力 通航动力并表口径
- 问题：动研所与南方公司把 AES100 等产品划归通航动力后，这部分销售额还在航发动力表里吗
- 结论：在。南方公司持股 26.5938%，经《一致行动协议》可支配 47.1429% 表决权、控制过半董事席位，**实际控制 → 纳入合并报表**（公告 2026-012 明示）；收入 100% 并表，但归母只享 26.59%，73.41% 为少数股东损益
- 新增：wiki/entities/航发动力.md
- 更新：wiki/index.md
- 来源：航发动力公告 2026-004 / 2026-012、第一财经、`raw/companies/航空装备Ⅱ/600893_SH_航发动力.md`、VPS `income_statement`
- 备注：产品应为 AES100（非 ASE100）；通航动力单体财务未披露，合并范围明细待年报附注

## [2026-11-30] lint | index 全量重建（55 页）
- 工具：tools/wiki_lint.py
- 变更：index.md 补全 24 篇行业研判 + 26 篇来源摘要 + 实体页；wiki_lint.py 死链解析增加「重名优先 wiki 页」规则（此前行业同名双链因 `07_行业研究/` 与 `wiki/syntheses/` 重名被误判为死链）
- 结果：页面 55 篇、入链 156、死链 0 / 孤儿页 0 / 未收录 0 / frontmatter 齐备
- 备注：此前批次失败导致 41 条未收录、12 条误报死链，本次一并清理

## [2026-11-30] ingest | 半导体、水泥（B 方案试点：脚本骨架 + LLM 补判断）
- 新工具：`tools/industry_skeleton.py`（脚本生成骨架：8 期趋势/兄弟行业对比/124 行业位次/估值口径/成分股 TOP10/产业链/跟踪清单），判断部分由 LLM 用 edit 补 6 处标记块
- 新增：wiki/syntheses/半导体.md（193 行）、wiki/syntheses/水泥.md（170 行）
- 实测 token（DSH 会话投影 `tokenUsage.totals`）：半导体 输入 19,229 / 输出 7,920 / 缓存读 349,056；水泥 输入 19,169 / 输出 8,870 / 缓存读 435,584
- 成本折算：单行业约 42 万处理量（其中缓存读约 39 万，按 0.1 元/M 计），实际约 0.08–0.10 元/行业；100 个行业约 8–10 元
- 备注：6 次 edit 往返导致缓存读偏高；若改为 1 次 write 整页，预计可降到约 1/3；口径仍为财务 20260630 / 现金流 20251231 / 行情 2026-11-27

## [2026-12-02] query | 美的集团财务费用由负转正
- 问题：美的财务费用 2019—2025 年长期为负，2026 年转正且金额高，为什么
- 结论：主因 2026 年人民币持续升值，外币货币性项目产生汇兑损失（前三季度汇兑及其他倒算约 +81.92 亿）；且汇兑损失计入经常性损益、套保衍生工具收益计入非经常性损益，造成「财务费用虚高、扣非虚低」。利息净收入仍为正（前三季度约 40.64 亿），转正与偿债能力无关（2026Q3 净现金约 396 亿）
- 新增：wiki/syntheses/美的集团财务费用转正.md
- 更新：wiki/index.md
- 来源：VPS `fintech_db.income_statement`（2019—2025）；美的 2026 三季报（2026-10-30）/半年报（2026-08-29）；新华财经人民币汇率复盘（2026-07-31）；`raw/companies/白色家电/000333_SZ_美的集团.md`
- 备注：三季报未单列汇兑损益，81.92 亿为倒算；半年报附注汇兑损失 59.76 亿/上年收益 27.63 亿为二手整理，待 PDF 原文复核；2026 年报未出
