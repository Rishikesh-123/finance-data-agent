-- TODO (you): each query should return 0 rows when the data is healthy.
-- Ideas:
--   * duplicate (company, period, metric) rows
--   * negative revenue
--   * Q1+Q2+Q3+Q4 revenue that doesn't tie to the 10-K annual total (within 0.5%)
--   * companies with gaps in their quarter sequence

-- Check 1: missing quarters. Two neighbouring quarters more than 110 days apart means one is missing.
-- Known result: 5 rows (AAPL, AMZN, GOOGL, META, NVDA): the SEC data really lacks those quarters. Microsoft used to be a 6th row until clean() was fixed to filter 10-K years before removing duplicates.
SELECT ticker, prev_end, period_end, CAST(days_between AS INTEGER) AS days
FROM (
  SELECT ticker, period_end,
         LAG(period_end) OVER (PARTITION BY ticker ORDER BY period_end) AS prev_end,
         julianday(period_end) - julianday(LAG(period_end) OVER (PARTITION BY ticker ORDER BY period_end)) AS days_between
  FROM v_revenue_by_quarter
)
WHERE days_between > 110
ORDER BY ticker, period_end;

-- Check 2: impossible margins. Healthy data returns zero rows.
SELECT ticker, period_end, gross_margin_pct, operating_margin_pct
FROM v_margins
WHERE gross_margin_pct < 0 OR gross_margin_pct > 100 OR operating_margin_pct > 100;
