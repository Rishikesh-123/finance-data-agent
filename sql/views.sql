-- Views the dashboard and the agent read from.

-- Ticker to the company's SEC name. agent/ask.py keeps this one out of the model's prompt.
DROP VIEW IF EXISTS v_company_names;
CREATE VIEW v_company_names AS SELECT ticker, name FROM companies;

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

-- Growth against the quarter that ended about a year earlier, found by its date.
-- Fiscal years are 52 or 53 weeks long, so "a year" is 350 to 380 days.
-- If that quarter is missing, the growth stays empty.
DROP VIEW IF EXISTS v_growth;
CREATE VIEW v_growth AS
SELECT q.ticker, q.period_end, q.revenue,
  p.period_end AS year_ago_period_end,
  p.revenue AS revenue_year_ago,
  ROUND(100.0 * (q.revenue - p.revenue) / p.revenue, 1) AS yoy_growth_pct
FROM v_quarterly q
LEFT JOIN v_quarterly p
  ON p.ticker = q.ticker
  AND julianday(q.period_end) - julianday(p.period_end) BETWEEN 350 AND 380
WHERE q.revenue IS NOT NULL;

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
