-- TODO (you): write these views yourself.
-- 1. v_revenue_by_quarter : ticker, fiscal_year, fiscal_quarter, revenue
-- 2. v_margins            : gross margin and operating margin per company and quarter
-- 3. v_yoy_growth         : revenue growth versus the same quarter last year (hint: LAG)
-- 4. v_rankings           : top and bottom companies by latest-quarter growth

DROP VIEW IF EXISTS v_revenue_by_quarter;
CREATE VIEW v_revenue_by_quarter AS
SELECT c.ticker, f.period_start, f.period_end, f.value_usd AS revenue
FROM financials f
JOIN companies c ON c.company_id = f.company_id
JOIN metrics m ON m.metric_id = f.metric_id
WHERE m.metric_name = 'revenue';


DROP VIEW IF EXISTS v_quarterly;
CREATE VIEW v_quarterly AS
SELECT c.ticker, f.period_end,
  MAX(CASE WHEN m.metric_name = 'revenue' THEN f.value_usd END) AS revenue,
  MAX(CASE WHEN m.metric_name = 'cost_of_revenue' THEN f.value_usd END) AS cost_of_revenue,
  MAX(CASE WHEN m.metric_name = 'operating_income' THEN f.value_usd END) AS operating_income,
  MAX(CASE WHEN m.metric_name = 'net_income' THEN f.value_usd END) AS net_income
FROM financials f
JOIN companies c ON c.company_id = f.company_id
JOIN metrics m ON m.metric_id = f.metric_id
GROUP BY c.ticker, f.period_end;

DROP VIEW IF EXISTS v_margins;
CREATE VIEW v_margins AS
SELECT ticker, period_end, revenue,
  ROUND(100.0 * (revenue - cost_of_revenue) / revenue, 1) AS gross_margin_pct,
  ROUND(100.0 * operating_income / revenue, 1) AS operating_margin_pct
FROM v_quarterly
WHERE revenue IS NOT NULL;

DROP VIEW IF EXISTS v_growth;
CREATE VIEW v_growth AS
SELECT ticker, period_end, revenue,
  LAG(revenue, 4) OVER (PARTITION BY ticker ORDER BY period_end) AS revenue_year_ago,
  ROUND(100.0 * (revenue - LAG(revenue, 4) OVER (PARTITION BY ticker ORDER BY period_end))
    / LAG(revenue, 4) OVER (PARTITION BY ticker ORDER BY period_end), 1) AS yoy_growth_pct
FROM v_quarterly
WHERE revenue IS NOT NULL;

-- Latest quarter per company, with growth and margins side by side, and rankings.
-- Used for questions like "who is growing fastest right now?".
DROP VIEW IF EXISTS v_latest_rank;
CREATE VIEW v_latest_rank AS
WITH latest AS (
  SELECT ticker, MAX(period_end) AS period_end
  FROM v_growth
  WHERE yoy_growth_pct IS NOT NULL
  GROUP BY ticker
)
SELECT g.ticker, g.period_end, g.revenue, g.yoy_growth_pct,
       m.gross_margin_pct, m.operating_margin_pct,
       RANK() OVER (ORDER BY g.yoy_growth_pct DESC) AS growth_rank,
       RANK() OVER (ORDER BY m.operating_margin_pct DESC) AS op_margin_rank
FROM latest l
JOIN v_growth g ON g.ticker = l.ticker AND g.period_end = l.period_end
JOIN v_margins m ON m.ticker = g.ticker AND m.period_end = g.period_end;
