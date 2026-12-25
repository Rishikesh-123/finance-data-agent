# Case study: Finance Data Agent

*Draft. The "who did what" and "what I verified" sections are written to match what actually happened.
Update the checkboxes as you do each thing, and write "What I learned" in your own words before publishing.*

## The problem

An analyst comparing companies spends hours pulling numbers out of SEC filings: the data is public, but it comes
as huge JSON files where one quarter appears many times, in different lengths, under different names.
Asking a chatbot for the numbers is faster, but nobody can tell whether the answer is right.

## What it does

A pipeline from raw SEC data to a question-answering tool for six large tech companies (Apple, Microsoft, Alphabet,
Amazon, Meta, Nvidia), 2008 to 2026:

1. **Extract:** downloads each company's SEC company-facts file.
2. **Transform (pandas):** 6,202 raw facts become 1,579 clean quarterly rows: dates converted, only three-month periods kept,
   duplicate filings removed, Q4 derived as the full year minus the three reported quarters.
3. **Load (SQLite):** three tables (companies, metrics, financials) with keys that make duplicates impossible.
4. **Views:** saved questions that hide the joins: revenue, a pivot putting four metrics side by side,
   margins, year-over-year growth (SQL window function `LAG`) and a ranking of the latest quarter.
5. **Agent:** a plain-English question goes to an AI model, which writes one SQL query. A guard checks it,
   a read-only connection runs it, and the result comes back as a table plus a chart.

## Who did what

I built this with Claude (an AI assistant) as a tutor and pair programmer.

- **Written by me:** the cleaning function `clean()` and the `load()` function in `scripts/etl.py`, the table design in `sql/schema.sql`, and the first SQL view (`v_revenue_by_quarter`).
- **Written by Claude, reviewed by me:** the pivot, margins, growth and ranking views, the data-quality checks, the safety guard, the charts, the agent, and the tests.
  *(Only keep "reviewed by me" once you have actually read each piece and can answer the questions in the walkthrough.)*

## The safety design

The model's SQL is untrusted. Three layers: the guard parses the SQL and allows exactly one `SELECT`
(no `DROP`, `DELETE`, stacked statements or `load_extension`), it forces a row limit, and the database is opened read-only.
19 tests try to break the guard.

## How the numbers were checked

Done:
- Apple's latest quarter (ending 2026-09-26): revenue $114.477B was worked out by hand from the filing figures (year minus three quarters), and the pipeline matches.
- Four SQL quality checks (no negative revenue, no impossible margins, quarters last about three months, no missing quarters). The last one found a real problem: **one quarter is missing per company** in the SEC data. It is documented and tested for, not hidden.

Still to do before claiming "hand-checked":
- [ ] Open one company's filing on sec.gov and confirm a revenue figure yourself.
- [ ] Redo one margin calculation (for example Apple's 47.9% gross margin) with a calculator from the figures in `v_quarterly`.

Note: `tests/test_answers.py` compares seven quarters with revenue figures Claude recalled from the companies' earnings
releases; those figures have not been looked up live, so they count as a sanity check, not as verification.

## Limits

Six companies only. The model can write valid SQL for a slightly different question than the one asked, so the tool prints the SQL it ran.
Derived Q4 numbers can be off by about $1M of rounding. The agent's live model path has been tested with a fake model
and still needs a run with a real API key.

## What I learned

*(Write this yourself. Prompts: what was the hardest bug? What would you tell someone starting their first ETL?
What did the Amazon rows with an end date before the start date teach you?)*
