# Finance Data Agent

Ask finance questions in plain English and get SQL, a table and a chart, built on
SEC quarterly filings cleaned through a Python ETL into SQLite.

> Work in progress. Target: Dec 31, 2026.

## Pipeline

```
SEC company facts API -> data/raw (JSON) -> scripts/etl.py (pandas clean)
  -> finance.db (tables + views + quality checks) -> agent/ask.py (LLM -> guarded SELECT)
  -> table + chart
```

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your SEC contact, later your API key
python scripts/download_sec.py
python scripts/etl.py
sqlite3 finance.db < sql/views.sql
pytest
python -m agent.ask "Which company grew revenue fastest last quarter?"
```

## Layout

| Folder | What's in it |
|---|---|
| `data/raw` | Untouched SEC JSON (not committed) |
| `data/clean` | Clean CSV output of the ETL |
| `scripts` | Download and ETL |
| `sql` | Schema, views, data-quality checks |
| `agent` | Question to SQL, safety guard, charts |
| `tests` | Guard tests and hand-checked answers |
| `docs` | Business question, cleaning log, sample questions |

## Problem, sample questions, limits

TODO: fill in Dec 27-29.
