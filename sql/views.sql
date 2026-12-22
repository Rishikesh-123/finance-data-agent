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
