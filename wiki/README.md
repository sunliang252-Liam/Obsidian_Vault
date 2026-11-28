---
title: wiki — 编译层
type: layer-charter
layer: L2
status: active
updated: 2026-11-28
---

# wiki/ — 编译层（可重写）

> 这一层只有**结论**，而且每条结论都能追到 raw 里的证据。

## 规则

1. **一实体一页**：公司、行业、主题、人物各占一页，不合并。
2. **可重建**：整页可随时重写，因为 raw 里的证据没动过。
3. **必回链**：结论后标 `（来源：[[raw/...]]，YYYY-MM-DD）`。
4. **不搬原文**：原文留在 raw，这里只写提炼与判断。
5. **互链**：公司页链行业页，行业页链上下游，避免孤岛（新页必须至少有一个入链）。

## 页面骨架

```markdown
---
title: 宝丰能源
type: entity/company
code: 600989.SH
industry: 化学原料
status: active
updated: YYYY-MM-DD
sources: ["raw/companies/化学原料/600989_SH_宝丰能源.md"]
---

## 一句话
## 商业模式与盈利来源
## 关键财务与估值水位
## 风险与反证
## 动态时间线（回链 raw/daily 各期）
```

## 现状

- 本目录目前只有骨架：`README.md`（本文件）、`index.md`（总索引 + 迁移表）。
- 实体页尚未生成：素材已在 `raw/companies/`（5,569 篇），行业素材仍在根目录 `07_行业研究/`。
- 迁移按 `index.md` 的表分批进行，**旧目录迁完即删**，不做双份。
