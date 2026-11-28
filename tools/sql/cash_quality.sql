# cash_quality.sql — 年度 EBITDA / FCF 口径（引擎① 的数据层）
#
# 用法：由 tools/cash_quality.py 读取并替换占位符后，经 VPS 只读 SQL（ro-sql）执行。
#   {{period}}  年报报告期，如 '20251231'（引擎统一用年报，季报不可混比）
#   {{filter}}  行过滤，如 "i.ts_code = '600519.SH'" 或
#               "i.ts_code IN (SELECT con_code FROM sw_member m JOIN sw_industry s
#                              ON s.index_code = m.index_code
#                              WHERE s.level='L2' AND s.industry_name='白酒Ⅱ')"
#   {{limit}}   行数上限
#
# 取数优先级（按实测空值率）：
#   EBITDA: income_statement.ebitda（年报覆盖 99.8%）→ fina_indicator.ebitda → ebit + 折旧摊销
#   FCF:    cash_flow_statement.free_cashflow（空 10.5%）→ n_cashflow_act − c_pay_acq_const_fiolta
#   两个来源都缺 → source='none'，后续标「不适用」，不填数。
WITH base AS (
    SELECT
        i.ts_code,
        i.end_date,
        substr(i.end_date, 1, 4)::int                AS report_year,
        i.revenue,
        i.n_income_attr_p                            AS net_profit,
        i.ebit,
        i.ebitda                                     AS ebitda_income,
        f.ebitda                                     AS ebitda_fina,
        cf.free_cashflow,
        cf.n_cashflow_act,
        cf.c_pay_acq_const_fiolta,
        COALESCE(cf.depr_fa_coga_dpba, 0)
          + COALESCE(cf.amort_intang_assets, 0)
          + COALESCE(cf.lt_amort_deferred_exp, 0)    AS da
    FROM income_statement i
    LEFT JOIN fina_indicator f
           ON f.ts_code = i.ts_code AND f.end_date = i.end_date
    LEFT JOIN cash_flow_statement cf
           ON cf.ts_code = i.ts_code AND cf.end_date = i.end_date
    WHERE i.end_date = '{{period}}'
      AND i.revenue IS NOT NULL
      AND ({{filter}})
)
SELECT
    ts_code,
    report_year,
    revenue,
    net_profit,
    CASE
        WHEN ebitda_income IS NOT NULL THEN ebitda_income
        WHEN ebitda_fina   IS NOT NULL THEN ebitda_fina
        WHEN ebit IS NOT NULL THEN ebit + da
        ELSE NULL
    END AS ebitda,
    CASE
        WHEN free_cashflow IS NOT NULL THEN free_cashflow
        WHEN n_cashflow_act IS NOT NULL AND c_pay_acq_const_fiolta IS NOT NULL
            THEN n_cashflow_act - c_pay_acq_const_fiolta
        ELSE NULL
    END AS fcf,
    c_pay_acq_const_fiolta AS capex,
    ebit,
    CASE
        WHEN ebitda_income IS NOT NULL THEN 'income.ebitda'
        WHEN ebitda_fina   IS NOT NULL THEN 'fina.ebitda'
        WHEN ebit IS NOT NULL THEN 'ebit+DA'
        ELSE 'none'
    END AS ebitda_source,
    CASE
        WHEN free_cashflow IS NOT NULL THEN 'cashflow.free_cashflow'
        WHEN n_cashflow_act IS NOT NULL AND c_pay_acq_const_fiolta IS NOT NULL
            THEN 'ocf-capex'
        ELSE 'none'
    END AS fcf_source
FROM base
ORDER BY ts_code
LIMIT {{limit}}
