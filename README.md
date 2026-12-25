# Finance Data Agent

Ask finance questions in plain English and get the SQL, a table and a chart back.
Built on SEC quarterly filings for six large tech companies (AAPL, MSFT, GOOGL, AMZN, META, NVDA),
cleaned with a pandas ETL into SQLite, with a safety guard between the AI model and the database.

**The problem:** an analyst comparing companies spends hours pulling numbers out of SEC filings.
Here they type "Which company grew revenue fastest last quarter?" and get a checked answer in seconds.

## How it works

```mermaid
flowchart LR
    A[SEC company-facts API] --> B[data/raw JSON]
    B --> C[scripts/etl.py<br/>pandas: clean, dedupe, derive Q4]
    C --> D[(finance.db<br/>3 tables)]
    D --> E[sql/views.sql<br/>revenue, pivot, margins, growth, ranking]
    Q[Plain-English question] --> F[agent/ask.py<br/>model writes one SELECT]
    E --> F
    F --> G{agent/guard.py<br/>single SELECT only,<br/>LIMIT added}
    G -- blocked --> X[Error shown, nothing runs]
    G -- safe --> H[Read-only connection]
    H --> I[Table + chart<br/>line for time, bar for categories]
```

Three layers keep the database safe: the guard parses the SQL and allows exactly one `SELECT`,
it forces a `LIMIT`, and the connection itself is opened read-only.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your SEC contact and your ANTHROPIC_API_KEY
python scripts/download_sec.py
python scripts/etl.py
sqlite3 finance.db < sql/views.sql
pytest
python -m agent.ask "Which company grew revenue fastest last quarter?"
python -m agent.ask --demo "Which company grew revenue fastest last quarter?"   # no API key needed
python scripts/run_samples.py     # re-creates docs/sample_answers.md
```

## What is in the data

| Layer | What it is |
|---|---|
| `companies`, `metrics`, `financials` | 1,579 clean quarterly rows: revenue, cost of revenue, operating income, net income |
| `v_revenue_by_quarter` | revenue only |
| `v_quarterly` | the four metrics side by side (a pivot) |
| `v_margins` | gross and operating margin % |
| `v_growth` | revenue growth vs the same quarter a year earlier |
| `v_latest_rank` | each company's latest quarter with growth and margin ranks |

## Checked, not just built

- `pytest` runs 44 tests: the guard (19 cases, including tricks like `load_extension` and stacked statements), chart choice, the agent flow with a fake model, data-quality checks, and answers compared with revenue figures recalled from published earnings releases and with hand-worked margins.
- `sql/quality_checks.sql` holds four queries that return zero rows when the data is healthy.
- See [docs/sample_answers.md](docs/sample_answers.md) for 10 saved questions with their SQL and results.
- See [docs/cleaning_log.md](docs/cleaning_log.md) for every data problem found and how it was handled.

## Limits (read these before trusting an answer)

- **Six companies only**, all large US tech. Not a market-wide dataset.
- **One quarter is missing per company** in the SEC data (for example Microsoft has no quarter ending 2022-06-30). Growth figures for the four quarters after a gap compare against the wrong quarter. The quality check lists them.
- **Q4 is derived**: SEC 10-K filings give full years, so Q4 = year minus the three quarters. It can differ from a company's own press release by about $1 million of rounding.
- **Some old quarters have no cost of revenue**, so gross margin is empty there.
- **The model can write valid SQL that answers a slightly different question.** The guard stops unsafe SQL, not wrong SQL. The agent prints the SQL it used so you can check it.
- Demo mode only answers the saved sample questions.

## Layout

| Folder | What's in it |
|---|---|
| `data/raw` | Untouched SEC JSON (not committed) |
| `data/clean` | Clean CSV output of the ETL |
| `scripts` | Download, ETL, sample runner |
| `sql` | Schema, views, data-quality checks |
| `agent` | Question to SQL, safety guard, charts |
| `tests` | Guard, charts, agent flow, quality checks, answer checks |
| `docs` | Business question, cleaning log, sample questions, case study |
