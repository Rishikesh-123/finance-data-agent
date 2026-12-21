"""Step 2: turn raw SEC JSON into clean quarterly tables and load them into SQLite.

Run:  python scripts/etl.py
This is YOUR part: the cleaning decisions are what interviewers will ask about.
Log every problem you find in docs/cleaning_log.md.

Shape of the raw JSON, for one tag:
    data["facts"]["us-gaap"][TAG]["units"]["USD"] -> list of dicts like
    {"start": "2024-07-01", "end": "2024-09-30", "val": 94930000000,
     "fy": 2025, "fp": "Q4", "form": "10-K", "filed": "2024-11-01", "frame": "CY2024Q3"}
"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import CLEAN_DIR, COMPANIES, DB_PATH, METRIC_TAGS, RAW_DIR  # noqa: E402


def extract(ticker: str) -> pd.DataFrame:
    """Read one company's raw JSON into a long DataFrame:
    columns ticker, metric, tag, start, end, val, fy, fp, form, filed, frame.
    """
    data = json.loads((RAW_DIR / f"{ticker}.json").read_text())
    facts = data["facts"].get("us-gaap", {})
    rows = []
    for metric, tags in METRIC_TAGS.items():
        for tag in tags:
            for item in facts.get(tag, {}).get("units", {}).get("USD", []):
                rows.append({"ticker": ticker, "metric": metric, "tag": tag, **item})
    return pd.DataFrame(rows)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """TODO (you): return one row per ticker, metric and fiscal quarter.

    Things to handle and write up in docs/cleaning_log.md:
    - Parse start, end and filed as dates.
    - Keep only ~3-month periods (end - start between about 80 and 100 days).
      10-K filings report full years, so Q4 often has to be derived as
      annual minus Q1+Q2+Q3. Decide whether you do that, and note it.
    - The same quarter appears in many filings (restated later). Remove
      duplicates by keeping the most recently filed value.
    - Several tags can mean "revenue". Pick one per company and period.
    - Missing values: decide what to drop or leave as NULL, and why.
    """
    df = df.copy()
    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["filed"] = pd.to_datetime(df["filed"])
    df["days"] = (df["end"] - df["start"]).dt.days
    df=df.sort_values("filed")
    df=df.drop_duplicates(subset=["ticker", "metric", "start", "end"], keep="last")
    quarters = df[(df["days"] >= 80) & (df["days"] <= 100)]
    years = df[(df["days"] >= 350) & (df["days"] <= 380)]
    new_rows = []
    for _, y in years.iterrows():
        q = quarters[(quarters["ticker"] == y["ticker"]) & (quarters["metric"] == y["metric"]) & (quarters["start"] >= y["start"]) & (quarters["end"] <= y["end"])]
        if len(q) == 3:
            row = y.copy()
            row["start"] = q["end"].max() + pd.Timedelta(days=1)
            row["val"] = y["val"] - q["val"].sum()
            row["days"] = (y["end"] - row["start"]).days
            row["fp"] = "Q4"
            new_rows.append(row)
    return pd.concat([quarters, pd.DataFrame(new_rows)], ignore_index=True)
    



def load(df: pd.DataFrame, conn: sqlite3.Connection) -> None:
    """TODO (you): run sql/schema.sql, then insert rows into your tables."""
    raise NotImplementedError


def main() -> None:
    raw = pd.concat([extract(t) for t in COMPANIES], ignore_index=True)
    print(f"extracted {len(raw):,} raw facts")
    tidy = clean(raw)
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    tidy.to_csv(CLEAN_DIR / "financials_quarterly.csv", index=False)
    with sqlite3.connect(DB_PATH) as conn:
        load(tidy, conn)
    print(f"loaded {len(tidy):,} rows into {DB_PATH.name}")


if __name__ == "__main__":
    main()
