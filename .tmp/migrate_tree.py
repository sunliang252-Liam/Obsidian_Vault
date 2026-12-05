# -*- coding: utf-8 -*-
"""一次性迁移：把行业页移入 wiki/syntheses/行业/{一级}/{二级}.md 两级目录。

- 二级页：wiki/syntheses/{L2}.md  →  wiki/syntheses/行业/{L1}/{L2}.md
- 一级页：wiki/syntheses/{L1}.md  →  wiki/syntheses/行业/{L1}/{L1}.md（与文件夹同名，作为入口页）
- 分类树：wiki/syntheses/申万行业分类树.md → wiki/syntheses/行业/申万行业分类树.md
不动文件名、不改内容；wikilink 按 basename 解析，搬家后仍有效。
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(".")
SYN = ROOT / "wiki" / "syntheses"
IND = SYN / "行业"
DATA = ROOT / "wiki" / "_data" / "2026-12-05_全市场财务评分_FY2025.json"

data = json.loads(DATA.read_text(encoding="utf-8"))
l1 = [x["name"] for x in data["industries"]["l1"]]
l2 = [{"name": x["name"], "l1": x["l1"]} for x in data["industries"]["l2"]]
l1_set = set(l1)

moved, created_dirs, missing = 0, [], []

# 二级页
for x in l2:
    src = SYN / f"{x['name']}.md"
    dst_dir = IND / x["l1"]
    dst = dst_dir / f"{x['name']}.md"
    if not dst_dir.exists():
        dst_dir.mkdir(parents=True, exist_ok=True)
        created_dirs.append(str(dst_dir))
    if src.exists():
        if dst.exists():
            src.unlink()  # 目标已存在（重复运行），删源
        else:
            src.rename(dst)
            moved += 1
    elif not dst.exists():
        missing.append(str(src))

# 一级页：{L1}/{L1}.md
for name in l1:
    src = SYN / f"{name}.md"
    dst_dir = IND / name
    if not dst_dir.exists():
        dst_dir.mkdir(parents=True, exist_ok=True)
        created_dirs.append(str(dst_dir))
    dst = dst_dir / f"{name}.md"
    if src.exists() and src != dst:
        if dst.exists():
            src.unlink()
        else:
            src.rename(dst)
            moved += 1
    elif not dst.exists():
        missing.append(str(src))

# 分类树移入 行业/ 根
tree_src = SYN / "申万行业分类树.md"
tree_dst = IND / "申万行业分类树.md"
if tree_src.exists():
    IND.mkdir(parents=True, exist_ok=True)
    if tree_dst.exists():
        tree_src.unlink()
    else:
        tree_src.rename(tree_dst)
        moved += 1

print("moved", moved, "| dirs", len(created_dirs), "| missing", len(missing))
if missing:
    print("missing sample", missing[:5])
# 文件树概览
print("行业/ 下目录数", len([p for p in IND.iterdir() if p.is_dir()]))
print("行业/ 下文件数", len([p for p in IND.iterdir() if p.is_file()]))
print("syntheses 根目录剩余 md", len(list(SYN.glob("*.md"))), sorted(p.name for p in SYN.glob("*.md")))
