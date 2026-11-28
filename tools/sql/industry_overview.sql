# industry_overview.sql — 行业汇总（引擎④ 的数据层）
#
# 由 tools/industry_brief.py 替换占位符后经 VPS 只读 SQL 执行。
#   {{period}}  报告期，留空则取 industry_profile 里最新一期
#   {{filter}}  行业过滤，如 "industry_name = '白酒Ⅱ'"
#
# 口径：industry_profile 是按报告期汇总的行业财务快照（n_stocks / 营收 / 净利 / 增速 / 中位毛利、ROE、PE、PB）。
# 注意：报告期口径（年报 / 半年报 / 季报）不可混比，输出时必须注明期次。
SELECT
    industry_name,
    end_date,
    n_stocks,
    revenue_sum,
    np_sum,
    revenue_yoy,
    np_yoy,
    gross_margin_med,
    roe_med,
    pe_med,
    pb_med
FROM industry_profile
WHERE end_date = (SELECT max(end_date) FROM industry_profile)
  AND ({{filter}})
ORDER BY revenue_sum DESC NULLS LAST
LIMIT {{limit}}
