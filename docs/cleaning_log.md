# Cleaning log

Every problem the ETL found, and what was done about it. (Draft written with Claude's help from what we
found together; edit it into your own words before you show it to anyone.)

| # | Problem | Example | How it was handled | Where |
|---|---------|---------|--------------------|-------|
| 1 | Dates arrive as text | `"2025-09-27"` as a string | converted with `pd.to_datetime`, stored as `YYYY-MM-DD` text so sorting works | `clean()` |
| 2 | One list mixes 3, 6, 9 and 12-month totals | a 12-month figure next to a 3-month one | kept only periods of 80 to 100 days | `clean()` |
| 3 | Duplicates: the same quarter is repeated in later filings | Apple: 624 rows became 244 | sorted by filing date, kept the latest | `clean()` |
| 4 | Q4 is never reported on its own | 10-K gives a full year only | Q4 = full year minus the three quarters | `clean()` |
| 5 | Rolling 12-month totals look like years | Amazon rows with end before start | years must come from a 10-K, and the three quarters must end before the year ends | `clean()` |
| 6 | Restated rows from 8-K filings are less reliable | same quarter, different value | years taken from 10-K filings only | `clean()` |
| 7 | Same quarter, start date one day apart | Microsoft broke the primary key | final dedupe on company, metric and end date | `clean()` |
| 8 | Revenue is filed under 3 different tags | SalesRevenueNet, RevenueFromContractWithCustomer..., Revenues | all three mapped to one `revenue` metric | `config.py` |
| 9 | Different history lengths | Google has 187 rows, Nvidia 290 | kept as is, questions about long history are limited per company | known limit |
| 10 | Some rows lack fiscal-year labels | missing `fy` / `fp` | stopped relying on them, used dates instead | `clean()` and `schema.sql` |
| 11 | One quarter missing per company | Microsoft, quarter ending 2022-06-30 | not fixed (the SEC data does not have it); detected by `missing_quarters` | `sql/quality_checks.sql` |
| 12 | Some old quarters have no cost of revenue | Microsoft 2007 to 2008 | margins shown as empty, not guessed | `v_margins` |

Totals: 6,202 raw facts for the four metrics became 1,579 clean rows, of which 405 are revenue quarters.
