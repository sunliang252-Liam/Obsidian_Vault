# -*- coding: utf-8 -*-
"""补丁：中证2000 专项文案、并入页双口径提示、note 映射修复、zz2000 统计字段。"""
from pathlib import Path

# ---------- industry_score.py ----------
p = Path("tools/industry_score.py")
t = p.read_text(encoding="utf-8")

# 1) row 增加 list_date
old = '            "market": u.get("market") or "",'
new = '            "market": u.get("market") or "",\n            "list_date": u.get("list_date") or "",'
assert old in t
t = t.replace(old, new, 1)

# 2) note_link_map 兼容北交所文件用 _SZ_ 后缀
old = '''        if len(parts) >= 3 and parts[0].isdigit() and len(parts[0]) == 6:
            out[f"{parts[0]}.{parts[1]}"] = stem'''
new = '''        if len(parts) >= 3 and parts[0].isdigit() and len(parts[0]) == 6:
            code, mkt = parts[0], parts[1]
            out[f"{code}.{mkt}"] = stem
            # 北交所档案存在用 _SZ_ 后缀的历史命名，两种后缀都映射到 .BJ
            if code[:2] in ("92", "43", "83", "87"):
                out[f"{code}.BJ"] = stem
                out[f"{code}.SZ"] = stem'''
assert old in t
t = t.replace(old, new, 1)

# 3) build_indices 增加 zz2000 统计
old = '''        members = [r for r in rows if r[key]]
        agg = _agg(members)
        agg["label"] = label'''
new = '''        members = [r for r in rows if r[key]]
        agg = _agg(members)
        agg["label"] = label
        if key == "zz2000":
            new26 = [r for r in members if (r.get("list_date") or "").startswith("2026")]
            agg["n_new2026"] = len(new26)
            agg["mv_new2026"] = sum(r["total_mv"] for r in new26 if r["total_mv"])
            agg["mv_total"] = sum(r["total_mv"] for r in members if r["total_mv"])
            agg["min_mv"] = min((r["total_mv"] for r in members if r["total_mv"]), default=None)
            pool = [r for r in rows if r["market"] != "北交所" and r["total_mv"]
                    and "ST" not in (r["name"] or "") and "退" not in (r["name"] or "")
                    and not (r["hs300"] or r["zz500"] or r["zz1000"])]
            agg["n_pool"] = len(pool)'''
assert old in t
t = t.replace(old, new, 1)

# 4) CSV 增加 list_date
old = '"ts_code", "name", "market", "l1", "l2", "note",'
new = '"ts_code", "name", "market", "list_date", "l1", "l2", "note",'
assert old in t
t = t.replace(old, new, 1)

p.write_text(t, encoding="utf-8")
print("industry_score patched")

# ---------- render_score_pages.py ----------
p = Path("tools/render_score_pages.py")
t = p.read_text(encoding="utf-8")

# 5) 并入页：顶部加双口径提示
old = '''        f"> 数据：`wiki/_data/2026-12-05_全市场财务评分_FY2025.json`（VPS 只读库 fintech_db）｜"
        f"财务口径 2025 年报（20251231）｜行情 2026-12-04｜方法见 [[{CONCEPT_PAGE}]]。"
        f"本页只做数据陈列，不构成投资建议。",
        "",
        one,
        fin_note,'''
new = '''        f"> 数据：`wiki/_data/2026-12-05_全市场财务评分_FY2025.json`（VPS 只读库 fintech_db）｜"
        f"财务口径 2025 年报（20251231）｜行情 2026-12-04｜方法见 [[{CONCEPT_PAGE}]]。"
        f"本页只做数据陈列，不构成投资建议。",
        "",
        ("**口径提示**：本节为 **2025 年报**口径，上方研判段为 **2026 半年报**口径，两者不可混比。"
         "\\n" if merged else ""),
        one,
        fin_note,'''
assert old in t
t = t.replace(old, new, 1)

# 6) page_index：zz2000 专用页首与来源
old = '''        f"> 成分口径：`index_components` 快照（库内最新 2026-04-30）｜财务口径 2025 年报（20251231）｜行情 2026-12-04。",'''
new = '''        ("> 成分口径：**近似重建**（沪深市场剔除沪深300/中证500/中证1000 成分与 ST 后，按总市值取前 2000）"
         "｜财务口径 2025 年报（20251231）｜行情 2026-12-04。"
         if key == "zz2000" else
         "> 成分口径：`index_components` 快照（库内最新 2026-04-30）｜财务口径 2025 年报（20251231）｜行情 2026-12-04。"),'''
assert old in t
t = t.replace(old, new, 1)

# 7) 来源表成分行按 zz2000 区分
old = '''        f"| 成分股名单 | `index_components`（VPS 只读库 fintech_db） | 2026-04-30 快照 |",'''
new = '''        (f"| 成分股名单 | 近似重建（沪深剔除三大指数成分+ST 后按总市值取前 2000；库内无 932000 官方成分） | 市值 2026-12-04 |"
         if key == "zz2000" else
         f"| 成分股名单 | `index_components`（VPS 只读库 fintech_db） | 2026-04-30 快照 |"),'''
assert old in t
t = t.replace(old, new, 1)

# 8) 数据缺口：zz2000 去掉重复 note，换成详细口径
old = '''        note,
        gap_line(members),'''
new = '''        (zz2000_gap(idx) if key == "zz2000" else note),
        gap_line(members),'''
assert old in t
t = t.replace(old, new, 1)

# 9) 顶部 zz2000 note 保留一份（原 note 在整体分布后），改为简短
old = '''    zz2000_note = (
        "> **中证2000 成分口径为近似重建**：库内无 932000.CSI 官方成分，本页按「沪深市场（剔除北交所）"
        "→剔除沪深300/中证500/中证1000 成分→剔除 ST/退市→按最新总市值取前 2000 名」生成，"
        "与中证指数公司官方样本存在差异（尤其新股、停牌与流动性筛选），**不可等同于官方成分**。"
    )'''
new = '''    zz2000_note = (
        "> **中证2000 成分为近似重建**：库内无 932000.CSI 官方成分，按「沪深市场（剔除北交所）"
        "→剔除沪深300/中证500/中证1000 成分→剔除 ST/退市→按最新总市值取前 2000 名」生成，"
        "**不可等同于官方成分**；偏差见下「口径与数据缺口」。"
    )'''
assert old in t
t = t.replace(old, new, 1)

# 10) 插入 zz2000_gap 函数（放在 page_index 之前）
anchor = "def page_index("
func = '''def zz2000_gap(idx: dict) -> str:
    n_new = idx.get("n_new2026")
    share = (idx.get("mv_new2026") or 0) / idx["mv_total"] * 100 if idx.get("mv_total") else None
    min_mv = (idx.get("min_mv") or 0) / 1e8
    return "\\n".join([
        "- **成分口径为近似重建，非官方成分**：先剔除沪深300/中证500/中证1000 成分与 ST/退市，"
        f"在剩余候选池（{idx.get('n_pool', '—')} 家）中按 2026-12-04 总市值取前 2000；入选边界 ≈ **{min_mv:.2f} 亿元**。",
        f"- **最大偏差来自次新股**：近似库中 {n_new} 家为 2026 年新上市，合计总市值占比约 **{share:.1f}%**"
        "（官方样本空间会剔除上市时间不足的证券），因此本页小盘/新股暴露显著高于官方中证2000。",
        "- 其余偏差：单日总市值 vs 官方调整期日均市值与流动性筛选；ST 仅按简称判断；"
        "成分时点为市值快照日（2026-12-04），无 2026-04-30 之后的官方调样。",
        "- 指数层 EBITDA/FCF/OCF 合计与 ROE 中位为**近似成分的等权汇总**，不可与指数收益或官方指数估值混比。",
    ])


'''
t = t.replace(anchor, func + anchor, 1)

p.write_text(t, encoding="utf-8")
print("renderer patched")
