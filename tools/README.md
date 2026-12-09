# tools/ — vault 运维与取数工具

> 本目录只放**操作这个 Obsidian 库的薄脚本**：读 vault、调 VPS 只读接口、打印清单。
> 约定：**零第三方依赖**（纯标准库）、能离线跑、不修改 `raw/` 既有内容、不自动改 wiki。
> 需要 psycopg / tushare / 写库权限的重活，一律放在 VPS（`/opt/fintech/repo/scripts/`），不进这个仓库。

## 1. 现有脚本

| 脚本 | 作用 | 出网 | 典型用法 |
|---|---|---|---|
| `wiki_search.py` | 全库 BM25 检索（中文单字+二元组切分） | 否 | `python tools/wiki_search.py "信贷脉冲" -k 10 --dir wiki` |
| `wiki_lint.py` | 体检：死链 / 孤儿页 / index 未收录 / frontmatter 缺失 / sources 为空 | 否 | `python tools/wiki_lint.py --strict` |
| `vps_query.py` | 通过 VPS 只读 SQL（MCP）取数，令牌存 `~/.dsh/config/ro_sql.json` | **是** | `python tools/vps_query.py sql "select ..."` |
| `ingest_prep.py` | ingest 前盘料：raw 里有什么、缺什么、日报覆盖到哪天 | 否 | `python tools/ingest_prep.py 行业 城商行Ⅱ` |
| `seat_game.py` | 生成 `raw/daily/<日期>_席位画像.md`（龙虎榜资金结构 + 席位行为画像） | 否（读本地 market JSON，调 lhb-analyzer 脚本） | `python tools/seat_game.py --date 2026-11-26` |
| `cash_quality.py` | 年度 EBITDA/FCF 快照（引擎① 数据层），支持按代码/行业/覆盖率 | **是**（VPS ro-sql） | `python tools/cash_quality.py --period 20251231 --sw-l2 白酒Ⅱ` |
| `industry_brief.py` | 行业汇总快照（引擎④ 输入）：营收/净利/增速/毛利/ROE/PE/PB + 成分股 TOP | **是**（VPS ro-sql） | `python tools/industry_brief.py --industry 白酒Ⅱ` |
| `industry_score.py` | 全市场 FY2025 财务质量评分底稿：FCF/EBITDA/OCF/ROE + 全市场分位加权评分，写 `wiki/_data/*.csv|json` | **是**（VPS ro-sql） | `python tools/industry_score.py [--dry]` |
| `render_score_pages.py` | 把评分底稿渲染成 124 篇二级 + 31 篇一级行业页、4 个指数库页、总览/方法/来源页与 `.base` 视图 | 否（读底稿写 wiki） | `python tools/render_score_pages.py` |
| `futu_probe.py` | 富途 OpenAPI 连通性自检（需本机启动 OpenD 并 `pip install futu-api`）：快照/历史K线/额度 | 是（连 OpenD） | `python tools/futu_probe.py --code HK.00700` |
| `futu_hk_pull.py` | 纯富途单源拉取港股 103 个行业板块成分股的三张财报（最新 FY），落 JSONL，支持断点续跑 | 是（futu-cli OAuth） | `python tools/futu_hk_pull.py [--limit N] [--workers 3]` |
| `futu_hk_snapshot.py` | 批量拉港股最新行情快照（每批≤400 只，价格/PE/PB/股息率/市值/52周/Beta/买卖盘），落 CSV | 是（futu-cli OAuth） | `python tools/futu_hk_snapshot.py` |
| `futu_hk_repair.py` | 修复首轮静默失败：正确解析 stderr 的 `RATE_LIMIT/retry after`，补抓财报与日K/周K，落独立文件断点续跑 | 是（futu-cli OAuth） | `python tools/futu_hk_repair.py --what financials --workers 2 --interval 1.6` |
| `futu_hk_merge.py` | 把多轮抓取的 JSONL/CSV 合并成可直接导入 VPS 的三份 CSV（财报/日K/周K，按主键去重） | 否 | `python tools/futu_hk_merge.py` |
| `vps_tunnel.py` | 本机代理被墙时的 VPS 本地端口转发（自动探测可用代理口，22022→SSH / 28080→ro-sql / 25432→PG） | 是（经本地代理） | `python tools/vps_tunnel.py` 然后 `ssh -p 22022 root@127.0.0.1` |
| `ssh_proxy.py` | 给 `ssh -o ProxyCommand` 用的 CONNECT 代理封装（备用方案） | 是（经本地代理） | `ssh -o ProxyCommand="python tools/ssh_proxy.py %h %p" root@<vps>` |
| `event_tag.py` | 公司事件时间线（公告+调研，按规则分类） | 否（扫本库 raw/daily） | `python tools/event_tag.py --code 600519 --name 贵州茅台 --days 60` |
| `industry_score.py` | 全市场财务评分底稿（支持 `--years` 多年年报，逐年独立评分） | **是**（VPS ro-sql） | `python tools/industry_score.py --years 2023,2024,2025` |
| `company_3y_section.py` | 把 2023–2025 三年财务数据追加到 raw 公司档案页（幂等标记块） | 否 | `python tools/company_3y_section.py --industry 白酒Ⅱ` |

## 2. 其他组件

| 文件 | 作用 |
|---|---|
| `sql/cash_quality.sql` | 引擎① 的 EBITDA/FCF 计算 SQL（年报口径 + 取数优先级 + source 标注），`cash_quality.py` 读取并替换占位符 |
| `sql/industry_overview.sql` | 引擎④ 的行业汇总 SQL（`industry_profile` 最新报告期） |
| `config/event_rules.yaml` | 公告事件关键词规则（业绩/资本运作/分红送转/股东行为/经营事项/风险/调研） |
| `config/seat_aliases.yaml` | 席位归并表（人工维护，每条必须带依据；未收录留空本身就是信号） |
| `import_hk_to_vps.sh` | 在 VPS 上执行的港股入库脚本：TRUNCATE + `\copy` 三张表 + 授权 reader + 校验（幂等） |

**仍然待建**：暂无。新增需求先在本表登记，再按 §4 的约定实现。

## 3. 运行环境

本机固定解释器（含 pandas/openpyxl，够用）：

```powershell
$py = "C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py tools\ingest_prep.py 行业 城商行Ⅱ
```

- 脚本本身只依赖标准库，Python 3.10+ 均可跑；
- 中文输出建议先设 `$env:PYTHONIOENCODING="utf-8"`（否则 Windows 控制台可能乱码）；
- `vps_query.py` 的令牌**不在本仓库**：`~/.dsh/config/ro_sql.json`（签发方式见 VPS README）。

## 4. 新增脚本的约定

1. 单文件、纯标准库、顶部 docstring 写清「用法 / 选项 / 退出码 / 口径」；
2. 只读 vault 时不许写文件；需要落盘时默认写到 `raw/daily/` 且文件名带日期（幂等、可覆盖同一天）；
3. 失败时写清「未取到 + 原因」，**不许编数**（AGENTS.md §3.4）；
4. 退出码：`0` 齐全/成功，`1` 有缺口/失败，方便串进脚本；
5. 加新脚本后同步更新本 README 的表格。

## 5. 与 VPS 的分工
```
VPS（算）                                    本地 vault（写）
├─ 数据仓库 fintech_db（5.5 GB）            ├─ raw/     事实层（只增不改）
├─ 引擎计算脚本 + 视图                       ├─ wiki/    编译层（LLM 独占写）
└─ ro-sql：只读 MCP（18080）  ──HTTP──▶     └─ tools/   薄客户端（本目录）
```

- 只有 `vps_query.py` 会出网（HTTP + Bearer Token，只读角色、有配额与审计）；
- 其余脚本都是纯本地文件操作，可在断网、VPS 挂掉时照常运行。

## 6. 注意

- 本库是 git 仓库，但 DSH 沙箱下 `.git/` 只读，**提交需人类在终端完成**；
- 工具不产出投资结论；任何页面写入仍按 AGENTS.md 的 ingest/query/lint 流程走。
