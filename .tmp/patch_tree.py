# -*- coding: utf-8 -*-
"""补丁 5（改）：加一层导航——申万行业分类树 + 每个二级页「上级类目」链接 + index 分组。"""
from pathlib import Path

p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")

# ---------------------------------------------------------------- 1) 常量
old = 'OVERVIEW_PAGE = "全市场财务评分总览"'
new = 'OVERVIEW_PAGE = "全市场财务评分总览"\nTREE_PAGE = "申万行业分类树"'
assert old in t
t = t.replace(old, new, 1)

# ---------------------------------------------------------------- 2) 新二级页模板加「上级类目」
old = '''        f"> 申万二级（一级：[[{ind['l1']}]]）｜成分股 {ind['n']} 家｜财务口径 2025 年报（20251231）｜"
        f"行情 2026-12-04｜评分中位 {sc(ind['score_median'])}（124 个二级中第 {rank}）。",
        "> 本页由规则从全市场财务底稿生成，只做数据陈列，不构成投资建议、不写目标价。",'''
new = '''        f"> 上级类目：[[{ind['l1']}]]（申万一级）｜[[{TREE_PAGE}]]",
        f"> 申万二级（一级：[[{ind['l1']}]]）｜成分股 {ind['n']} 家｜财务口径 2025 年报（20251231）｜"
        f"行情 2026-12-04｜评分中位 {sc(ind['score_median'])}（124 个二级中第 {rank}）。",
        "> 本页由规则从全市场财务底稿生成，只做数据陈列，不构成投资建议、不写目标价。",'''
assert old in t
t = t.replace(old, new, 1)

# ---------------------------------------------------------------- 3) 一级页加「上级类目」+ 分类树链接
old = '''        f"> 申万一级（31 个之一）｜下辖 {ind['n_l2']} 个二级、{ind['n']} 家公司｜财务口径 2025 年报（20251231）｜行情 2026-12-04。",
        "> 本页为**财务质量评分数据页**（公司全量明细见各二级行业页），不构成投资建议。",'''
new = '''        f"> 上级类目：[[{TREE_PAGE}]]｜下辖 {ind['n_l2']} 个二级类目",
        f"> 申万一级（31 个之一）｜下辖 {ind['n_l2']} 个二级、{ind['n']} 家公司｜财务口径 2025 年报（20251231）｜行情 2026-12-04。",
        "> 本页为**财务质量评分数据页**（公司全量明细见各二级行业页），不构成投资建议。",'''
assert old in t
t = t.replace(old, new, 1)

# ---------------------------------------------------------------- 4) 已并入页补「上级类目」（幂等）
anchor = "def merge_into_existing("
func = '''def ensure_parent_link(path: Path, l1: str) -> None:
    """在页面正文最前面（首个 ## 之前）插入「上级类目」链接，幂等。"""
    text = path.read_text(encoding="utf-8")
    if "上级类目：" in text:
        return
    line = f"> 上级类目：[[{l1}]]（申万一级）｜[[{TREE_PAGE}]]\\n"
    m = re.search(r"\\n## ", text)
    if m:
        text = text[:m.start()] + "\\n" + line + text[m.start():]
    else:
        text = text.rstrip() + "\\n\\n" + line
    path.write_text(text, encoding="utf-8")


'''
assert anchor in t
t = t.replace(anchor, func + anchor, 1)

# ---------------------------------------------------------------- 5) main：对 124 个二级页统一补父链
old = '''            merge_into_existing(path, section, props)
            _refresh_l2_header(path, ind, rank)
            (created if auto else merged).append(name)'''
new = '''            merge_into_existing(path, section, props)
            _refresh_l2_header(path, ind, rank)
            ensure_parent_link(path, ind["l1"])
            (created if auto else merged).append(name)'''
assert old in t
t = t.replace(old, new, 1)

old = '''            path.write_text(page_l2_new(name, ind, members, rank, market), encoding="utf-8")
            created.append(name)'''
new = '''            path.write_text(page_l2_new(name, ind, members, rank, market), encoding="utf-8")
            ensure_parent_link(path, ind["l1"])
            created.append(name)'''
assert old in t
t = t.replace(old, new, 1)

# ---------------------------------------------------------------- 6) 新增分类树页
old = '''    # —— 总览页
    write_overview(data, companies, l1, l2, market, by_l2)'''
new = '''    # —— 导航树页（一级→二级）
    write_tree(l1, l2, market)
    # —— 总览页
    write_overview(data, companies, l1, l2, market, by_l2)'''
assert old in t
t = t.replace(old, new, 1)

anchor = "def write_overview("
func = '''def write_tree(l1: list[dict], l2: list[dict], market: dict) -> None:
    """申万行业分类树：根页 → 31 个一级 → 124 个二级。只做导航，不含结论。"""
    l2_by_l1: dict[str, list[dict]] = {}
    for x in l2:
        l2_by_l1.setdefault(x["l1"], []).append(x)
    L = [
        "---",
        f"title: {TREE_PAGE}",
        "type: overview",
        "tags: [行业分类, 申万, 导航]",
        f"created: {TODAY}",
        f"updated: {TODAY}",
        f'sources: ["[[{SOURCE_PAGE}]]"]',
        "status: active",
        "---",
        "",
        f"# {TREE_PAGE}（SW2021）",
        "",
        "> **根类目** → 31 个一级类目 → 124 个有成分股的二级类目。",
        f"> 层级：[[{TREE_PAGE}]] → [[农林牧渔]] …（一级）→ [[种植业]] …（二级）→ 公司财务评分页。",
        "> 本页只做导航，不含研判结论；口径见 [[财务质量综合评分]]，全市场排行见 [[全市场财务评分总览]]。",
        "",
        "## 一、一级类目总表（31 个）",
        "",
        "| # | 一级类目 | 二级数 | 家数 | 评分中位 | 二级类目入口 |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for i, x in enumerate(l1, 1):
        subs = l2_by_l1.get(x["name"], [])
        names = " · ".join(f"[[{s['name']}]]" for s in subs)
        L.append(f"| {i} | [[{x['name']}]] | {len(subs)} | {x['n']} | {sc(x['score_median'])} | {names} |")
    L += ["", "## 二、分类明细（一级 → 二级）", ""]
    for i, x in enumerate(l1, 1):
        subs = l2_by_l1.get(x["name"], [])
        L.append(f"### {i}. [[{x['name']}]]（{x['n']} 家 / {len(subs)} 个二级）")
        L.append("")
        if subs:
            L.append(" · ".join(f"[[{s['name']}]]（{sc(s['score_median'])}）" for s in subs))
        else:
            L.append("- 无二级类目")
        L.append("")
    L += [
        "## 三、说明",
        "",
        "- 一级 / 二级均为**申万 SW2021**；本库数据库与既有目录只有申万分类，无 Wind 11/24 体系映射。",
        "- 有 10 个二级类目无上市成分股（林业Ⅱ、农业综合Ⅱ、其他家电Ⅱ、旅游零售Ⅱ、体育Ⅱ、"
        "本地生活服务Ⅱ、其他银行Ⅱ、社交Ⅱ、油气开采Ⅱ、医疗美容），按规则不建页，故本页只列 124 个。",
        "- 一级页「公司 TOP 30」为节选，公司全量明细见对应二级页；无二级归属的 20 家公司只出现在一级页汇总。",
        "",
        "## 来源表",
        "",
        "| 内容 | 来源 | 日期 |",
        "|---|---|---|",
        "| 行业层级与成分股家数 | `sw_industry` / `sw_member`（VPS fintech_db，SW2021） | 当前有效成分 |",
        "| 评分中位 | `wiki/_data/2026-12-05_全市场财务评分_FY2025.json` | 财务 20251231 |",
        "",
    ]
    (SYN / f"{TREE_PAGE}.md").write_text("\\n".join(L), encoding="utf-8")


'''
assert anchor in t
t = t.replace(anchor, func + anchor, 1)

# ---------------------------------------------------------------- 7) 重写 update_index：一级→二级分组
a = t.find("def update_index(l1, l2, companies):")
b = t.find("def update_log(")
assert a != -1 and b != -1
new_func = '''def update_index(l1, l2, companies):
    idx = WIKI / "index.md"
    text = idx.read_text(encoding="utf-8")
    l2_by_l1: dict[str, list[dict]] = {}
    for x in l2:
        l2_by_l1.setdefault(x["l1"], []).append(x)
    lines = [
        IDX_START,
        "",
        f"## 行业财务评分库（{TODAY}，FY2025 年报口径）",
        "",
        f"- [[{TREE_PAGE}]] — **行业层级导航**：根类目 → 31 个一级类目 → 124 个二级类目",
        f"- [[{OVERVIEW_PAGE}]] — 全市场 {len(companies)} 家：口径、31 个一级与 124 个二级行业排行、四大指数速览（{TODAY}）",
        f"- [[{CONCEPT_PAGE}]] — 评分方法：ROE/OCF率/FCF率/EBITDA率 四项加权分位、金融业替代口径与五个局限",
        f"- [[{SOURCE_PAGE}]] — 底稿来源：VPS fintech_db 三表 + 申万分类 + 指数成分，含覆盖率与数据缺口",
        "",
        "### 指数库",
        "",
        "- [[沪深300成分股财务评分]] — 300 家按综合评分降序全量排行",
        "- [[中证500成分股财务评分]] — 500 家按综合评分降序全量排行",
        "- [[中证1000成分股财务评分]] — 1000 家按综合评分降序全量排行",
        "- [[中证2000成分股财务评分]] — 2000 家按综合评分降序全量排行（成分近似重建，见页内说明）",
        "",
        "### 一级类目（31）→ 二级类目（124，括号内为评分中位）",
        "",
    ]
    for x in l1:
        subs = l2_by_l1.get(x["name"], [])
        if not subs:
            lines.append(f"- **[[{x['name']}]]**：无二级类目")
            continue
        lines.append(f"- **[[{x['name']}]]**：" + " · ".join(
            f"[[{s['name']}]]（{sc(s['score_median'])}）" for s in subs))
    lines += ["", IDX_END, ""]
    block = "\\n".join(lines)
    if IDX_START in text and IDX_END in text:
        pre = text.split(IDX_START)[0]
        post = text.split(IDX_END, 1)[1]
        text = pre + block + post
    else:
        text = text.rstrip() + "\\n\\n" + block
    idx.write_text(text, encoding="utf-8")


'''
t = t[:a] + new_func + t[b:]

p.write_text(t, encoding="utf-8")
print("patched tree/navigation")
