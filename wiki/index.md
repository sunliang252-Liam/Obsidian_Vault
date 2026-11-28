---
title: wiki 总索引
type: index
layer: L2
status: active
updated: 2026-11-28
---

# 总索引

## 三层现在在哪

| 层 | 路径 | 状态 |
|---|---|---|
| L1 原始层 | [`raw/`](../raw/README.md) | ✅ 已建：`companies/` 5,569 篇、`daily/` 245 篇 |
| L2 编译层 | `wiki/` | 🟡 骨架（本页 + README），实体页待生成 |
| L3 指令层 | [`agent/AGENTS.md`](../agent/AGENTS.md) | ✅ 已建：三层约定 + 每日检索流水线 |

## 每日入口

- [情报总览](../raw/daily/00_情报总览.md) — 今天采了什么、缺了什么
- 最近一期：[2026-11-27 公告机会日报](../raw/daily/2026-11-27_公告机会日报.md) ｜ [盘后](../raw/daily/2026-11-27_公告机会日报-盘后.md) ｜ [龙虎榜](../raw/daily/2026-11-27_龙虎榜明细.md) ｜ [资金异动](../raw/daily/2026-11-27_资金异动.md)

## 公司资料入口（raw/companies）

- [申万行业名录](../raw/companies/00_申万行业名录.md)
- [新股名录](../raw/companies/00_新股名录.md) ｜ [北交所名录](../raw/companies/北交所/00_北交所名录.md)
- [档案覆盖总览](../raw/companies/00_公司档案覆盖总览.md) ｜ [公司档案主表.base](../raw/companies/公司档案主表.base)

## 未迁移的实体素材（过渡期只读）

> 这些目录归属已定但尚未搬家，见下方迁移表。暂按根目录相对路径访问。

- [行业研究](../07_行业研究/00_行业景气度总览.md) ｜ [全行业排行明细](../07_行业研究/01_全行业排行明细.md)
- [财务审计总览](../08_审计与质地/00_财务审计总览.md) ｜ [优质生意池](../08_审计与质地/01_优质生意池.md)
- [宏观：现货价格看板](../06_Macro_Data/Spot_Price_Dashboard_Full.md) ｜ [现货代理报告](../06_Macro_Data/Spot_Proxy_Report.md)
- 投资笔记：`Investments/` ｜ 人物：`People/` ｜ 技术：`03_Technical/`、`Tech & Learning/`
- 旧版总盘：[00_Dashboard](../00_Dashboard.md)（迁移完成后并入本页）

---

# 迁移表（B 方案：分批，迁完删旧名）

原则：**一次搬一类、搬完立刻修链、跑一次 `git status` 复核**；旧目录迁空即删，不保留双份。

| 批 | 从 | 到 | 内容 | 验收 |
|---|---|---|---|---|
| 0 | `02_Company_Analysis/`、`01_Daily/` | `raw/companies/`、`raw/daily/` | 公司资料、每日检索 | ✅ 2026-11-28 完成（5,572 / 245 文件数一致） |
| 1 | `00_Inbox/`、`Inbox/`、`Daily Notes/`、`00_新转换文档索引.md` | `raw/inbox/` | 收件箱、剪藏、转换索引 | 剪藏与 Base 视图仍可用；`app.json` 的 `newFileLocation` 改到位 |
| 2 | `04_Resources/` | `raw/assets/` | 附件、年报原件、PPT | 全库附件引用不断；`app.json` 的 `attachmentFolderPath` 改到位 |
| 3 | `07_行业研究/` | `wiki/industry/` | 行业景气、排行、深读、结构图 Canvas | 124 篇行业深读链接不断；Dashboard 改指本页 |
| 4 | `08_审计与质地/`、`06_Macro_Data/` | `wiki/audit/`、`wiki/macro/` | 审计总览、优质生意池、宏观看板 | 两个 `.base` 的过滤条件改到新路径 |
| 5 | `Investments/`、`People/` | `wiki/theses/`、`wiki/people/` | 投资笔记、人物背景 | 只改路径，正文不动 |
| 6 | `Tech & Learning/`、`03_Technical/`（笔记部分） | `wiki/tech/` | 技术笔记、宏观综合中枢 | 「同名两份 PDF」择一保留 |
| 7 | `03_Technical/Tools/`、`.tools/` | `agent/scripts/` | 抓取/切片脚本 | 脚本内硬编码路径同步更新 |
| 8 | `05_Templates/` | `agent/templates/` | 日记、剪藏模板 | `templates.json`、`daily-notes.json` 改到位 |
| 9 | `obsidian使用练习/` | `raw/_archive/` | 嵌套练习库 | 不参与检索，不建入链 |
| 10 | 根目录残留：`未命名.base`、`未命名.canvas`、`未命名/`、空 `Inbox/`、空 `Daily Notes/` | 删除 | 试验残渣 | `git status` 无遗漏 |

**每批完成后必做**

1. `grep` 旧路径前缀，确认 0 命中；
2. 打开一次相关 `.base` / `.canvas` / 模板，确认视图没空；
3. `.obsidian/` 里指向旧目录的配置同步改；
4. 在 `agent/AGENTS.md` 的台账里划掉该批。
