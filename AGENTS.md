# AGENTS.md (root)

本库采用三层结构，规则全部在 [`agent/AGENTS.md`](agent/AGENTS.md)，**动手前必读**。

- `raw/` — 原始层，只追加：上市公司资料 `companies/`、每日检索 `daily/`
- `wiki/` — 编译层，可重写：一实体一页 + 总索引 [`wiki/index.md`](wiki/index.md)
- `agent/` — 指令层：流程、脚本、模板、状态

一句话：**raw 存证据，wiki 存结论，agent 存规则。** 写任何内容前先判断它属于哪层。
