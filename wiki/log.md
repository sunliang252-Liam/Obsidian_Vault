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

## [2026-12-02] query | 白色家电行业与 11 家公司质地对比
- 问题：查白色家电行业情况，并比较行业内上市公司质地，放入 comparisons
- 结论：行业 2026H1 营收 5,850 亿（−1.6%）、净利 523 亿（−5.9%）、毛利率中位 18.3%（2025 年 21.3%）；CR5 96.5%，国内零售 −9.9%、出口 +2.4%。质地分四层：美的/格力/海尔居首（ROE 19%–20%、OCF/净利 1.2–1.6、扣非 94%–96%）；TCL智家/海信家电/惠而浦为细分高回报但高波动；长虹美菱/雪祺电气薄利；*ST康佳（净资产 −60.8 亿）/澳柯玛/春兰（主业空心化）壳化或亏损
- 新增：wiki/comparisons/白色家电公司质地对比.md
- 更新：wiki/index.md（对比栏目由「暂无」改为本篇）
- 来源：VPS `industry_profile`/`income_statement`/`cash_flow_statement`/`balance_sheet`/`business_profile`/`report_metrics`/`stk_daily_basic`/`stk_dividend`；`07_行业研究/行业深读/白色家电·深读.md`；美的 2026 半年报；`raw/companies/白色家电/*.md`
- 备注：康佳无估值数据、长虹美菱 PE 缺失；2026H1 ROE 为半年未年化；除美的外其他公司 2026 三季报未纳入；股息率仅计 2025 年度方案

## [2026-12-02] query | 家用电器 7 个二级行业的公司质地对比与优质公司池
- 问题：把家电一级下所有二级行业逐一做公司质地对比，并筛出 ROE≥10%、营收增长>0、OCF>0、FCF>0、EBITDA>0 的优秀公司，结论落到 entity
- 结论：家电 7 个二级（有数据的 6 个）共 90 家，五指标达标 15 家（17%）：白色家电 4（美的/海尔/TCL智家/惠而浦）、小家电 5（苏泊尔/科沃斯/莱克/小熊/北鼎）、零部件 5（三花/盾安/禾盛/热威/汉宇）、厨卫 1（奥普）、黑色家电 0、照明 0。行业分化：白电净利 −5.9%、小家电 −14.0%、厨卫 −44.6%、照明 −53.1%、零部件 −10.1%，仅黑电因长虹低基数 +56.1%
- 新增：wiki/comparisons/{黑色家电,小家电,厨卫电器,照明设备,家电零部件}公司质地对比.md（5 篇）；wiki/entities/家用电器优质公司池.md
- 更新：wiki/comparisons/白色家电公司质地对比.md（补第九节五指标筛选）、wiki/index.md、wiki/log.md
- 来源：VPS `fintech_db.industry_profile`/`income_statement`/`fina_indicator`/`cash_flow_statement`/`business_profile`/`stk_daily_basic`/`sw_industry`/`sw_member`；`raw/companies/白色家电|黑色家电|小家电|厨卫电器|照明设备Ⅱ|家电零部件Ⅱ/*.md`
- 备注：五指标为 2025 年报口径（2026 中报 FCF/EBITDA 未重算）；「其他家电Ⅱ」801117.SI 库内无成分股，未能成页；康佳/长虹美菱估值缺失；PE 中位数多处被微利公司放大

## [2026-12-02] ingest | 六家机构 2026Q3 十大流通股东共现
- 原始资料：`raw/assets/2026-11-30_六家机构Q3十大流通股东共现.xlsx`（Sheet1 命中≥2、Sheet2 机构画像、Sheet3 共现组合、Sheet4 仅1家；数据期 2026-09-30，Wind 二次加工）
- 新增：wiki/sources/2026-11-30-六家机构Q3十大流通股东共现.md、wiki/concepts/机构持股共现.md
- 更新：wiki/index.md、wiki/overview.md
- 结论：六家主体（高盛/UBS/摩根士丹利/摩根大通/巴克莱/中信香港）合计命中 1,208 只 A 股，≥2 家共现 548 只（2 家304/3 家150/4 家70/5 家19/6 家5）；UBS+摩根士丹利共现最高（185 只，Jaccard 27.5%），中信香港因客户资金性质独立（Jaccard 6.9%–11.0%）；共现度与质量反向（多主体命中 ROE 中位 1.5% vs 单家 2.6%，PE 63.8 vs 48.2），6/6 全命中 5 只均为小市值/业绩差/高估值题材股；大市值共现集中在半导体次新（长鑫、沐曦、燧原、摩尔线程）
- 备注：只有期末名单、无环比增减仓；持股比例为披露比例简单加总≠AUM；高盛/摩根大通仅单一账户主体；"亏损率"实为净利同比<0 占比；估值/财务字段时点未标注
