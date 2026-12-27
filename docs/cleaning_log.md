# Cleaning log

Problems found in the raw SEC data and what `clean()` in `scripts/etl.py` does about each one.
Counts come from the data loaded in December 2026: 6,202 raw facts in, 1,612 rows out.

| # | Problem | Example | How it is handled | Rows affected |
|---|---------|---------|-------------------|---------------|
| 1 | Companies use different tags for the same thing, and switch over time | Apple revenue: `SalesRevenueNet` to 2016, then `Revenues`, then `RevenueFromContractWithCustomerExcludingAssessedTax` | Read every tag listed in `config.py` as one metric, and store the tag used in `source_tag` | All revenue and cost of revenue rows |
| 2 | Filings mix three-month, six-month, nine-month and full-year figures | A second-quarter 10-Q also reports the six months to date | Keep periods of 80 to 100 days as quarters, and 350 to 380 days only to work out Q4 | 1,567 facts of other lengths dropped |
| 3 | The same quarter appears in many filings, and sometimes the value changed | Apple, quarter ended 2009-06-27: revenue first filed as $8.337B, later as $9.734B | Keep the most recently filed value | 3,279 quarterly facts became 1,356; 66 of those had more than one value |
| 4 | Many companies report the full year but not a separate Q4 | Apple, quarter ended 2026-09-26: $114.477B is worked out, not reported | Q4 = 10-K full year minus Q1, Q2 and Q3, only when all three quarters exist | 259 rows derived |
| 5 | Full-year figures also appear in filings that are not a 10-K | 10-Q, 8-K and proxy statements | Use only 10-K years to work out Q4 | 225 annual facts ignored |
| 6 | My own bug: duplicates were removed before the 10-K filter, so the 10-K copy was sometimes thrown away | Microsoft was missing its fiscal Q4 2022 | Filter to 10-K first, then remove duplicates | 36 rows recovered |
| 7 | One quarter was filed with two start dates, a day apart | Microsoft, quarter ended 2016-09-30: starts 2016-07-01 and 2016-07-02 | Remove duplicates again on company, metric and end date | 3 rows removed |
| 8 | Some early quarters are not in the SEC data at all | Meta has nothing between 2011-09-30 and 2012-03-31 | Left as a gap, not filled in. Found by check 1 in `sql/quality_checks.sql` | 5 gaps, one each for AAPL, AMZN, GOOGL, META and NVDA |
| 9 | One quarter was filed with two end dates, a day apart, so it was counted twice | Nvidia: 2010-07-31 and 2010-08-01, both with revenue of $811M | Use the end date that most facts give | 3 rows removed |
| 10 | Fiscal calendars differ | Nvidia's latest quarter ended 2026-10-25, Apple's 2026-09-26 | Store the real quarter-end date instead of a label like "Q3" | All rows |
