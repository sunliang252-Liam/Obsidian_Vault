# CLAUDE.md

本库的规范统一写在 [`AGENTS.md`](AGENTS.md)（Karpathy LLM Wiki 模式的 schema 层）。

Claude Code 等只认 `CLAUDE.md` 的 agent 请直接按 `AGENTS.md` 执行，要点：

- 三层：`raw/`（只读事实层）、`wiki/`（LLM 独占写）、`AGENTS.md`（规范层）。
- 开工顺序：读 `AGENTS.md` → 读 `wiki/index.md` → 再动手。
- 三种操作：Ingest / Query / Lint，细节见 `AGENTS.md` 第 3 节。
- 写页面必带 frontmatter（7 字段），并同步更新 `wiki/index.md` 和 `wiki/log.md`。
- 绝不修改 `raw/` 下的既有文件。
- 本库是 A 股投研库：正文不做投资建议、不给目标价；口径不一致时必须标注。
