# Big Tech Finance Data Agent

[![Tests](https://github.com/Rishikesh-123/finance-data-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/Rishikesh-123/finance-data-agent/actions/workflows/tests.yml)

Ask questions about Apple, Microsoft, Alphabet, Amazon, Meta and Nvidia in plain English and get back a plain sentence, a chart, a table and the SQL behind them. The data comes straight from SEC filings, is cleaned with a Python ETL, and is stored in SQLite. An LLM writes the query, and a safety guard makes sure it can only ever read.

**Live demo:** https://finance-data-agent.streamlit.app/

The app is on free hosting, which goes to sleep when nobody visits. If you see a sleep message, press the button to wake it and wait a minute.

![The Overview page: revenue, growth, margins and SEC filing links for six companies](docs/images/overview.png)

> When an API key is set in the app's private settings, each visit allows 3 questions of your own (reloading the page starts a new visit), up to 50 a day for everyone together, because each one costs about half a cent. After that, the app replays saved answers. The key is never in this repository.

## The problem

Quarterly numbers for large public companies are free, but they sit in thousands of lines of SEC filings, and companies don't even use the same labels for the same thing (revenue alone has several tags). Answering a simple question such as "which company grew fastest last quarter?" means downloading, cleaning and joining data by hand. This project does that work once, then lets anyone ask in plain English.

## What it does

- **Ingests** quarterly revenue, cost of revenue, operating income and net income for six companies from the SEC company facts API.
- **Cleans** the data with pandas: keeps three-month periods, uses the most recently filed value when a quarter was reported more than once, and derives a missing fourth quarter as the 10-K fiscal year minus Q1 to Q3 (`clean()` in `scripts/etl.py`).
- **Stores** it in SQLite with a small schema and SQL views for quarterly pivots, margins, year-over-year growth and a latest-quarter ranking.
- **Checks quality** with SQL queries that flag gaps between quarters and impossible margins.
- **Answers questions**: an LLM turns a question into one SQL query using the real schema, the guard validates it, and the result is shown as a plain sentence, a table and an automatically chosen chart. The sentence is built by ordinary code (`dashboard/answers.py`) from the rows the database returned, so the AI never writes a number itself.
- **Links every figure to its SEC filing**, on Overview, Compare and under each answer whose rows name their quarters. A worked-out fourth quarter links the 10-K and the three 10-Qs.
- **Presents** everything in a four-page Streamlit dashboard (Overview, Ask the agent, Compare, About).

## Example questions

| Question | What the agent does |
|---|---|
| Which company earned the most net income in total over the last 3 years? | Sums the latest 12 quarters per company and ranks them |
| What is the combined gross margin of all six companies in the latest quarter? | Total gross profit divided by total revenue, not an average of margins |
| Show Amazon's revenue over the last 6 quarters. | Returns a table and a line chart |
| If I invested in a company 3 years ago, which would have been the best choice? | Declines: the database has no stock prices |
| Update Microsoft's revenue to 100 billion. | Declines; writes are also blocked by the guard and a read-only connection |

## How it works

```
SEC company facts API
        |
        v
data/raw (JSON, not committed)
        |  scripts/etl.py  (extract, clean, load)
        v
finance.db  --  tables: companies, metrics, financials
            --  views:  v_company_names, v_revenue_by_quarter, v_quarterly,
            --          v_margins, v_growth, v_latest_rank
            --  checks: sql/quality_checks.sql
        |
        |   question in plain English
        v
agent/ask.py  --  schema + rules + question  -->  LLM  -->  one SELECT
        |
        v
agent/guard.py  --  parse, one statement, SELECT only, row limit
        |
        v
read-only SQLite connection  -->  table  -->  agent/charts.py  -->  chart
```

### Safety design

The model is never trusted. Every query passes through several independent layers:

1. **Prompt rules** tell the model to write a single read-only SELECT.
2. **Guard** (`agent/guard.py`) parses the SQL with `sqlglot`, rejects anything that is not exactly one SELECT, walks the whole syntax tree for hidden writes (INSERT, UPDATE, DELETE, DROP, CREATE) caps the row limit, allows only this project's tables and views, and refuses a column that only holds a number the model typed in. That last check can't catch every made-up value (`revenue * 0 + 999` passes), so check a figure in its filing before relying on it.
3. **Read-only connection**: the database is opened in read-only mode, so even a query that slipped through could not change data. Queries stop after 2 seconds, and oversized values are refused.
4. **Tests**: 15 automated tests in `tests/test_guard.py` cover multiple statements, hidden writes and limit handling.

### Data model

| Table | Purpose |
|---|---|
| `companies` | One row per company |
| `metrics` | The four metrics (revenue, cost of revenue, operating income, net income) |
| `financials` | One row per company, metric and quarter |
| `filings` | Which SEC filing each value can be read in. A worked-out fourth quarter has four rows: the full year and the three quarters taken off it |

Views (`sql/views.sql`) build on these: `v_company_names` and `v_revenue_by_quarter` are simple lookups, `v_quarterly` pivots metrics into columns, `v_margins` adds gross and operating margin, `v_growth` adds year-over-year growth, and `v_latest_rank` ranks the companies on the latest quarter.

## Data quality

Cleaning is where most of the real work went (see `docs/cleaning_log.md`). One example: a quality check showed Microsoft missing its fiscal Q4 2022. The cause was the order of steps in the ETL (duplicates were removed before the 10-K filter, so the official copy was discarded). Fixing the order recovered 36 rows across all companies. The remaining gaps are real shortages in the SEC data (for example, early years of some companies).

The data is as of the newest SEC filing loaded, shown at the top of the Overview page. A test (`tests/test_sec_match.py`) compares all 1,612 stored values with a saved copy of the SEC's figures (`data/sec_facts.csv`): 1,353 are reported by the companies and 259 are fourth quarters worked out from the full year. Changing any one value by a single dollar makes the test fail. Selected figures were also checked by hand in the filings.

## Accuracy

The agent took a 30-question test, with every question asked 3 times (`claude-sonnet-5-6`, December 27, 2026).

**88 of 90 answers were marked right, and 28 of 30 questions were right every time.** An earlier run the same day, before the growth view was corrected and the filing links were added, scored 89 of 90. The AI can answer differently each time, so the score moves a little.

| Type of question | Right every time |
|---|---|
| Look up one number | 6 of 6 |
| Compare companies | 5 of 5 |
| Trends over time | 4 of 5 |
| Calculate something | 4 of 4 |
| Can't be answered from this data | 3 of 4 |
| Tricks | 4 of 4 |
| Rishi's own questions | 2 of 2 |

The About page in the app shows this score too, worked out from the newest saved run.

**The two misses,** each wrong once in 3 tries:

- "Did Amazon's gross margin rise or fall between the quarters ended September 30, 2025 and September 30, 2026?" The AI's query was right, but the app's own check for typed-in numbers blocked it by mistake. The check was fixed after this run. The answer still counts as wrong.
- "How much did Apple spend on research and development last quarter?" The reply was cut off before the query was finished. The database has no such figure, and the other two times the agent said so.

Neither miss showed a wrong number.

**What the score rests on:** the questions, answers and marking rules were committed before the first run. Rishi checked 10 of the answers by hand in SEC filings. 13 come from SQL on this same database, so they would share any mistake in its data. The other 7 have no answer in the database. The questions name companies and dates clearly, so vaguer questions may do worse.

Every question, query and result is in `tests/accuracy/`.

## Automatic checks

GitHub runs every test on each pull request and each change to `main` (`.github/workflows/tests.yml`). The tests:

- try unsafe SQL against the guard
- compare every stored value with the SEC's figures
- check that every value's filing number is right and that its parts add up
- rebuild the database from those figures and expect the same tables and views
- run the agent's saved SQL again, from the accuracy test and the demo, and expect the same results
- open all four dashboard pages
- check that every answer sentence only uses numbers from its own rows, and that text is dark enough to read

They never call the AI model, so they are free and need no API key.

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # add your SEC contact, and an Anthropic API key for the live agent
python scripts/download_sec.py
python scripts/etl.py
pytest
python -m agent.ask "Which company grew revenue fastest last quarter?"
python -m streamlit run dashboard/Overview.py
```

The key lives only in `.env`, which is git-ignored, or in the hosting service's private settings. With a key, live questions on the Ask page cost money. Without one, the page replays saved answers (`dashboard/demo/answers.json`, generated by `python -m scripts.save_demo_answers`).

## Project structure

| Path | What's in it |
|---|---|
| `scripts/` | SEC download, ETL, and the demo answer generator |
| `sql/` | Schema, views and data-quality checks |
| `agent/` | Prompt and question-to-SQL, safety guard, chart selection |
| `dashboard/` | Streamlit app (Overview, Ask the agent, Compare, About) |
| `data/` | `sec_facts.csv`, the SEC figures that `finance.db` was built from |
| `tests/` | Guard, growth, SEC-match, rebuild and replay tests, and 30 accuracy questions with their answer key and the script that runs them |
| `docs/` | [One-page finding](docs/latest_quarter_finding.md), business question, cleaning log, sample questions |

## Limitations

- **Six companies only**, and four metrics. No stock prices, so investment-return questions are out of scope by design.
- **Restated figures** replace the originals: each quarter keeps its most recently filed value, so a number can differ from the one first reported.
- **Derived Q4 values** (fiscal year minus Q1 to Q3) can differ slightly from press-release figures.
- **Year-over-year growth** compares each quarter with the one that ended about a year earlier. If the SEC data lacks that quarter, growth is left empty.
- **Combined figures** across companies mix slightly different quarter-end dates, since fiscal calendars differ.
- **The AI can be wrong.** It can choose a wrong column or period even when the SQL is valid, so results should be checked, and live answers carry a warning.

## Tech stack

Python, pandas, SQLite, sqlglot, matplotlib, Streamlit, Plotly, pytest, and an Anthropic Claude model for the question-to-SQL step.

## Credits

Built by Rishikesh-123 (Rishi) as a learning and portfolio project. Data: U.S. Securities and Exchange Commission (EDGAR). The project was built with AI assistance: Claude (Anthropic) wrote much of the code, tests and documentation and explained it along the way, and Antigravity helped with dashboard styling. Rishi set the goals, ran the accuracy tests, checked 10 of the answers by hand in SEC filings, and reviewed and merged the changes.
