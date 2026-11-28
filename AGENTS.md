# AGENTS.md — 本知识库的 Schema（LLM Wiki 规范）

> 本文件是 Karpathy「LLM Wiki」架构中的**第三层：Schema**。
> 它告诉任何 LLM Agent（Claude Code / Codex / DSH / OpenCode…）这个库怎么组织、
> 新增资料怎么入库、问题怎么回答、体检怎么做。
> 本文件由人类与 LLM 共同演化；LLM 可以在每次协作后提出修改建议，但改动需人类确认。

---

## 0. 角色分工

| 角色 | 职责 |
| --- | --- |
| **人类（你）** | 选源、提问、审阅产出、决定什么值得沉淀 |
| **LLM（我）** | 读源、写 wiki、维护双链与索引、记账、体检、把回答回填成页面 |

约定：**人类不手写 wiki，LLM 不修改 raw。** Obsidian 是 IDE，LLM 是程序员，wiki 是代码库。

本库的领域是**A 股上市公司研究**：raw 是公告、年报、行情与公司档案，wiki 是行业与公司的研判结论。

---

## 1. 三层架构

```
raw/     ← 事实层：原始资料，不可变（LLM 只读）
wiki/    ← 编译层：LLM 独占写；人类只读
AGENTS.md← 规范层：本文件
```

### 1.1 raw/ — 原始资料层（不可变）

- 存放：上市公司档案、每日信息检索产物、公告/年报原文、网页剪藏、PDF、图片。
- 规则：**只增不改、只增不删**。入库后原文永不编辑；如需修正，新建一份带 `-correction` 的源文件，并在原文件 frontmatter 里标注 `superseded_by`。
- 图片统一放 `raw/assets/`。

本库实际的 raw 布局（沿用既有结构，**不要为"规范化"重命名，会打断 5,569 处双链**）：

```
raw/
├── companies/     # 上市公司档案：{行业}/{代码}_{SH|SZ|BJ}_{简称}.md（5,569 篇）
│   ├── 00_申万行业名录.md / 00_公司档案覆盖总览.md
│   ├── 公司档案主表.base      # Bases 主表（9 视图）
│   └── {申万二级行业}/...
├── daily/         # 每日信息检索
│   ├── 00_情报总览.md
│   ├── YYYY-MM-DD_公告机会日报.md / -盘后.md
│   ├── YYYY-MM-DD_资金异动.md / _龙虎榜明细.md / _席位画像.md
│   └── 调研与互动/            # 机构调研雷达 + 纪要原文
└── assets/        # 附件（过渡期仍由 04_Resources/attachments 承担，见 §7）
```

- 命名：公司档案 `{代码}_{市场}_{简称}.md`；每日产物 `YYYY-MM-DD_{类型}.md`。
- **本库特有例外**：`raw/companies/` 的档案正文天然含 `[[公司名]]` 双链（互为同业索引），这与"raw 不参与双链"的通用约定不同，属既定设计，lint 已按此放行（见 §5）。

### 1.2 wiki/ — 知识编译层（LLM 独占写）

| 子目录 | 页面类型 | 内容 | 本库落地 |
| --- | --- | --- | --- |
| `wiki/index.md` | 目录页 | 全库页面清单 + 一句话摘要（**每次 ingest 必更新**） | 内容字典 |
| `wiki/log.md` | 流水账 | 只追加的时间线（ingest / query / lint） | 知识演化史 |
| `wiki/overview.md` | 总览页 | 这个库在回答什么问题、当前认知地图、活跃线索 | 研究地图 |
| `wiki/concepts/` | 概念页 | 方法论、原理、模式 | 行业/财务分析方法、陷阱清单 |
| `wiki/entities/` | 实体页 | 人、机构、公司、工具、项目 | 重点公司、实控人、机构 |
| `wiki/sources/` | 来源摘要页 | 与 raw 来源一一对应，提炼核心论点 | 一份来源或一组同源材料的摘要 |
| `wiki/syntheses/` | 综合页 | 跨多个来源的深度回答、专题研究 | **行业研判的主要产出形态** |
| `wiki/comparisons/` | 对比页 | A vs B 的横向对照表 | 同业对比、跨行业对比 |

规则：

- 一个来源至少产出 1 个 `sources/` 页，可能触及 5–15 个 concept/entity 页。
- 本库体量大（raw 5,800+ 篇），**来源页按"一组同源材料"建**（如 17 篇公司档案合成一篇《城商行Ⅱ公司档案集》），不逐篇建页；逐篇引用在 synthesis 内联完成。
- 新事实与旧页面冲突时，**不要静默覆盖**：在旧页对应位置用 callout 标注，并在两页互相链接。
- 页面之间用 `[[双链]]`；引用原文用"来源"小节列出 raw 路径与日期。

### 1.3 本文件 — 规范层

任何新会话开始时，先读本文件，再读 `wiki/index.md`，然后开工。

---

## 2. 页面格式

每个 wiki 页面必须有 YAML frontmatter：

```yaml
---
title: 页面标题
type: concept | entity | source | synthesis | comparison | overview
tags: [tag1, tag2]
created: 2026-04-04
updated: 2026-11-15
sources: ["[[2026-09-30-城商行Ⅱ·深读]]"]
status: stub | active | stable
---
```

正文结构（按类型，长度服从内容）：

- **concept**：一句话定义 → 为什么重要 → 关键要素 → 与其他概念的关系 → 开放问题
- **entity**：一句话是谁/是什么 → 关键事实 → 与库内其他页面的关系 → 相关来源
- **source**：原文信息（来源/日期/路径）→ 核心论点 3–7 条 → 关键数据摘录 → 与其他来源的关系 → 我的判断
- **synthesis**：问题 → 结论 → 论证链（带引用）→ 反例与不确定处 → 数据缺口 → 后续待查
- **comparison**：对比维度表 → 结论 → 适用场景

命名：

- 中文标题直接用中文文件名（`城商行Ⅱ.md` 合法），英文概念用 kebab-case。
- 一个页面只讲一件事；超过 800 行考虑拆分。
- 目录即分类，文件名不加编号前缀。

**本库补充约定（投研特有，必须遵守）**

1. **口径必须标**：行业指标（半年报/季报）与公司比率（年报）不可混比，表格旁注明。
2. **「未收录」≠「不存在」**：只有基础档的公司要写明"无风险研判段"。
3. **不许把罚单次数、时点不良率当风险结论**。
4. 文末必须有**来源表**（内容 / 来源 / 日期）与**数据缺口**小节。
5. 本库所有页面**不做投资建议**，不写目标价。

---

## 3. 工作流

### 3.1 Ingest（新资料入库）

**通用 9 步**（照搬 Karpathy LLM Wiki 模式）：

1. 人类把源文件放进 `raw/`（或给一个 URL / 一个"ingest X"指令）。
2. LLM 通读源文件；如有图片，先读文字，再按需看 `raw/assets/` 中的图片。
3. LLM 与人类确认 3–7 条核心要点（人类可指定侧重）。
4. 写 `wiki/sources/YYYY-MM-DD-标题.md` 摘要页。
5. 更新/新建相关 `concepts/`、`entities/` 页（增加交叉引用）。
6. 检查是否与现有页面冲突；冲突按 §1.2 规则标注。
7. 更新 `wiki/index.md`。
8. 追加 `wiki/log.md`：`## [YYYY-MM-DD] ingest | 标题`。
9. 若产出值得复用，更新 `wiki/overview.md` 的认知地图与活跃线索。

**本库三种常见 ingest，先盘料再动手**

| 指令                | 输入料                                                                                               | 产物                                         |
| ----------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| `ingest <申万二级行业>` | `raw/companies/<行业>/`（档案）+ `07_行业研究/行业深读/<行业>·深读.md`（规则生成）+ `01_全行业排行明细`（排名）+ `raw/daily/` 近 30 天 | `wiki/syntheses/<行业>.md`，可能加 1 个 concept 页 |
| `ingest 公司 <代码>`  | 该公司的 raw 档案 + 近期公告/调研                                                                             | `wiki/entities/<简称>.md`                    |
| `ingest 日报 <日期>`  | `raw/daily/YYYY-MM-DD_*.md`                                                                       | 更新当日 index/log，把受影响公司/行业挂链，不单独建页           |

`ingest <行业>` **必答的 7 问**（缺一不算写完）：① 一句话结论（判断非描述）② 靠什么赚钱（结构特殊处）③ 景气与估值水位（横向兄弟板块 + 纵向历史期）④ 成员分层（分层轴要讲清）⑤ 陷阱（按被误读概率排序，每条带反例）⑥ 跟踪清单（指标 + 阈值 + 具体公司）⑦ 数据缺口。

### 3.2 Query（提问）

1. 先读 `wiki/index.md` 定位候选页；必要时用 `tools/wiki_search.py "关键词"`。
2. 读候选页及其双链邻居。
3. 用带 `[[双链]]` 引用的方式回答。
4. **好的回答必须回填**：写成 `wiki/syntheses/` 或 `wiki/comparisons/` 新页，并更新 index 与 log。聊天记录会消失，wiki 不会。

### 3.3 Lint（体检，建议每周一次）

运行 `tools/wiki_lint.py`，处理报告中的：死链 / 孤儿页 / index 未收录 / 缺 frontmatter / 缺 sources / raw 层异常双链。另外人工看：提到但尚无独立页面的重要概念（候选清单）、可与联网检索补齐的数据缺口。

### 3.4 每日信息检索流水线（本库业务主线，不可跳过记账）

一天一轮，产物全部落 `raw/daily/`，**同一天重跑覆盖同名文件，不产生副本**。

| 步 | 动作 | 产物 | 触发技能 |
|---|---|---|---|
| 1 | 巨潮拉当日全量公告 → 规则初筛 | `YYYY-MM-DD_公告机会日报.md` | `ann-daily`（单跑 `ann-collector`） |
| 2 | 盘后复盘 | `YYYY-MM-DD_公告机会日报-盘后.md` | `ann-daily` / `post-market-review` |
| 3 | 龙虎榜 + 资金异动 + 席位画像 | `_龙虎榜明细.md` / `_资金异动.md` / `_席位画像.md` | `lhb-analyzer` |
| 4 | 机构调研 + 互动易（含纪要原文） | `调研与互动/YYYY-MM-DD_*.md` | `cninfo-survey-minutes` |
| 5 | 更新当日索引（采到什么、缺什么、为什么缺） | `00_情报总览.md`（追加） | — |
| 6 | 把受影响公司/行业挂进 wiki 对应页（只加"动态 + 回链"） | `wiki/**` | — |

硬约束：**幂等**（文件键 = 日期+类型，重跑覆盖）；**保真**（取数失败写"未取到 + 原因"，不许编数）；**去重**（不逐层复制）；**可追溯**（能回答"哪来的、什么时候"）。

---

## 4. index.md 与 log.md

- `index.md`：按「总览 / 概念 / 实体 / 来源 / 综合 / 对比」分组，每行 `- [[页面]] — 一句话摘要`。**ingest 后立即更新。**
- `log.md`：格式固定，便于 `grep "^## \[" wiki/log.md | tail -5`：

```
## [2026-11-28] ingest | 城商行Ⅱ
- 新增：wiki/sources/xxx.md
- 更新：wiki/syntheses/yyy.md, wiki/index.md
- 备注：一句话
```

---

## 5. 工具与约定

- 搜索：`tools/wiki_search.py "<关键词>" [-k 10] [--dir wiki|raw|all]`（纯标准库 BM25）
- 体检：`tools/wiki_lint.py [--strict]`
- Python 解释器（本机）：`C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`
- 版本：整个 vault 就是 git 仓库；`git log` 即知识演化史。**注意：DSH 沙箱下 `.git/` 只读**，提交需人类在 Obsidian/终端完成。
- Obsidian 设置：推荐启用 Graph view、Dataview、Bases。
- 语言：正文以中文为主；专有名词首次出现保留英文原文加括号注释。
- **lint 的本库差异**（`tools/wiki_lint.py` 已实现）：
  1. `raw/companies/`、`raw/daily/` 的正文含双链属设计内，`bare_link` 只扫 `raw/` 根目录；
  2. wiki 页会刻意引用 raw 档案与库外待迁移文件，故 `dead_link` 的解析范围是全库 markdown，而 `orphan`/`unindexed` 仍只针对 wiki 页面。

---

## 6. 底线

1. 不修改 `raw/` 下任何既有文件。
2. 不删除 wiki 页面；过时内容移到"历史/归档"小节或标 `status: deprecated`。
3. 每次写入都必须让 `index.md` 与 `log.md` 保持同步，否则等于白干。
4. 不确定就标注"待核实"，不要编造来源。
5. 不写投资建议、不给目标价。

---

## 7. 未迁移目录（过渡期只读）

以下目录**暂时留在根目录**，归属已定，按下表分批迁入；迁完即删旧名。**迁移前视为冻结：只读，不再新增内容**，新内容一律写进三层内。

| 现位置 | 归属 | 目标 |
|---|---|---|
| `00_Inbox/`、`Inbox/`、`Daily Notes/` | raw | `raw/inbox/` |
| `04_Resources/` | raw | `raw/assets/` |
| `07_行业研究/` | wiki | 规则深读 → `wiki/sources/`；人工研判 → `wiki/syntheses/` |
| `08_审计与质地/` | wiki | `wiki/audit/`（索引页 + Bases 保留原位） |
| `06_Macro_Data/` | wiki | `wiki/macro/` |
| `Investments/` | wiki | `wiki/theses/` |
| `People/` | wiki | `wiki/entities/` |
| `Tech & Learning/`、`03_Technical/` | wiki | `wiki/tech/`；`Tools/` 脚本 → `tools/` |
| `05_Templates/` | wiki | `wiki/_templates/` |
| `00_Dashboard.md` | wiki | 并入 `wiki/overview.md` |
| `obsidian使用练习/` | raw | `raw/_archive/` |

## 8. Obsidian 侧待办

- `.obsidian/daily-notes.json` 仍指向旧的 `01_Daily`，日记按钮会新建空目录；应改为 `raw/daily`。
- `.obsidian/app.json` 的 `attachmentFolderPath` 应改为 `raw/assets/`（现在指 `04_Resources/attachments`）。
