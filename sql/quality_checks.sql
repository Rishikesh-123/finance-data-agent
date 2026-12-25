-- Data-quality checks. Each query should return ZERO rows when the data is healthy.
-- Run them all with:  pytest tests/test_quality.py
--
-- Known issue (documented in docs/cleaning_log.md): check 4 returns exactly one
-- row per company, because each company has one quarter missing in the SEC data.

-- 1. Revenue should never be zero or negative.
-- name: non_positive_revenue
SELECT ticker, period_end, revenue
FROM v_revenue_by_quarter
WHERE revenue <= 0;

-- 2. Margins should be believable: gross margin between 0 and 100%, operating margin at most 100%.
-- name: impossible_margins
SELECT ticker, period_end, gross_margin_pct, operating_margin_pct
FROM v_margins
WHERE gross_margin_pct < 0 OR gross_margin_pct > 100 OR operating_margin_pct > 100;

-- 3. A "quarter" should last about 3 months (80 to 100 days).
-- name: odd_quarter_length
SELECT c.ticker, f.period_start, f.period_end,
       CAST(julianday(f.period_end) - julianday(f.period_start) AS INTEGER) AS days
FROM financials f
JOIN companies c ON c.company_id = f.company_id
WHERE julianday(f.period_end) - julianday(f.period_start) NOT BETWEEN 80 AND 100;

-- 4. Gaps: two neighbouring quarters more than 110 days apart means a quarter is missing.
-- name: missing_quarters
SELECT ticker, prev_end, period_end, CAST(days_between AS INTEGER) AS days
FROM (
  SELECT ticker, period_end,
         LAG(period_end) OVER (PARTITION BY ticker ORDER BY period_end) AS prev_end,
         julianday(period_end)
           - julianday(LAG(period_end) OVER (PARTITION BY ticker ORDER BY period_end)) AS days_between
  FROM v_revenue_by_quarter
)
WHERE days_between > 110
ORDER BY ticker, period_end;
