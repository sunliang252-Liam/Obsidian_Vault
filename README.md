# 第二大脑 · A 股投研（Obsidian × LLM Wiki）

本 vault 按 **[Andrej Karpathy 的 LLM Wiki 模式](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)**
搭建：让 LLM 增量编译并持续维护一层 markdown wiki，Obsidian 只当浏览器/IDE。

本库是该模式在**A 股上市公司研究**上的本地实例化：raw 落公告、年报、公司档案与每日检索，
wiki 出行业与公司的研判结论。

## 三层结构

```
raw/     事实层 —— 原始资料，只增不改（LLM 只读）
wiki/    编译层 —— LLM 独占写：concepts/entities/sources/syntheses/comparisons + index + log + overview
AGENTS.md 规范层 —— 告诉任何 agent 怎么维护这个库（核心配置）
```

## 目录

| 路径                     | 作用                                     |
| ---------------------- | -------------------------------------- |
| `raw/companies/`       | 上市公司档案：126 个申万二级行业 · 5,569 篇，不可变       |
| `raw/daily/`           | 每日信息检索：公告日报、盘后、龙虎榜、资金异动、机构调研           |
| `raw/assets/`          | 附件目录（过渡期仍用 `04_Resources/attachments`） |
| `wiki/index.md`        | 内容字典：所有页面 + 一句话摘要，**先读它**              |
| `wiki/log.md`          | 时间线：ingest / query / lint 记录           |
| `wiki/overview.md`     | 认知地图、活跃线索                              |
| `wiki/syntheses/`      | 行业与专题研判（当前主产出形态）                       |
| `wiki/sources/`        | 来源摘要页（一组同源材料一篇）                        |
| `wiki/concepts/`       | 分析方法与陷阱清单                              |
| `AGENTS.md`            | **Schema**：结构、约定、三种工作流，agent 必读        |
| `CLAUDE.md`            | Claude Code 兼容入口，指向 `AGENTS.md`        |
| `tools/wiki_search.py` | 全库 BM25 检索（零依赖）                        |
| `tools/wiki_lint.py`   | 体检：死链、孤儿页、index 覆盖、frontmatter         |

## 怎么用

1. **用 Obsidian 打开** `D:\Workspace\Obsidian_Vault` 作为 vault。
2. 每日流程：跑公告/龙虎榜/调研检索，产物落 `raw/daily/`（见 `AGENTS.md` §3.4）。
3. 对任意 agent 说：
   - 「ingest 城商行」→ 生成/更新 `wiki/syntheses/` 行业页，更新 index 与 log；
   - 「查一下 wiki 里关于 X 的内容」→ 先读 index，带双链引用作答，好答案回填成新页；
   - 「体检一下 wiki」→ 跑 lint 并处理问题。
4. 命令行工具：

```powershell
C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe tools\wiki_lint.py
C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe tools\wiki_search.py "城商行 净息差" -k 5
```

## 三条硬约定

1. **不改 `raw/`**：原始资料是事实来源，只读。
2. **写了页面就要更新 `index.md` 和 `log.md`**，否则等于白干。
3. **每个 wiki 页面都有 `sources:` frontmatter**，保证任何结论都能溯源。

## 版本

整个 vault 是 git 仓库，`git log` 即知识演化史。
