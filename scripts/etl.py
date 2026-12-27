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
from config import CLEAN_DIR, COMPANIES, DB_PATH, METRIC_TAGS, RAW_DIR, ROOT   # noqa: E402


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
    # Yearly rows: keep only the official 10-K copies FIRST, then remove duplicates.
    # (Doing it the other way round kept a later non-10-K copy of the year and then
    # dropped it, which lost Microsoft's fiscal 2022 year and its derived Q4.)
    years = df[(df["days"] >= 350) & (df["days"] <= 380) & (df["form"] == "10-K")]
    years = years.drop_duplicates(subset=["ticker", "metric", "start", "end"], keep="last")
    df=df.drop_duplicates(subset=["ticker", "metric", "start", "end"], keep="last")
    quarters = df[(df["days"] >= 80) & (df["days"] <= 100)]
    new_rows = []
    for _, y in years.iterrows():
        q = quarters[(quarters["ticker"] == y["ticker"]) & (quarters["metric"] == y["metric"]) & (quarters["start"] >= y["start"]) & (quarters["end"] <= y["end"])]
        if len(q) == 3 and q["end"].max() < y["end"]:
            row = y.copy()
            row["start"] = q["end"].max() + pd.Timedelta(days=1)
            row["val"] = y["val"] - q["val"].sum()
            row["days"] = (y["end"] - row["start"]).days
            row["fp"] = "Q4"
            new_rows.append(row)
    result = pd.concat([quarters, pd.DataFrame(new_rows)], ignore_index=True)
    result = result.sort_values("filed")
    result = result.drop_duplicates(subset=["ticker", "metric", "end"], keep="last")
    return result
    



def load(df: pd.DataFrame, conn: sqlite3.Connection) -> None:
    """TODO (you): run sql/schema.sql, then insert rows into your tables."""
    conn.executescript(
    "DROP TABLE IF EXISTS financials;"
    "DROP TABLE IF EXISTS metrics;"
    "DROP TABLE IF EXISTS companies;"
)
    conn.executescript((ROOT / "sql" / "schema.sql").read_text())
    for ticker in COMPANIES:
        name = json.loads((RAW_DIR / f"{ticker}.json").read_text())["entityName"]
        conn.execute("INSERT INTO companies (ticker, name) VALUES (?, ?)", (ticker, name))
    for metric in METRIC_TAGS:
        conn.execute("INSERT INTO metrics (metric_name) VALUES (?)", (metric,))
    company_ids=dict(conn.execute("SELECT ticker, company_id FROM companies"))
    metric_ids=dict(conn.execute("SELECT metric_name, metric_id FROM metrics"))
    rows=[]
    for r in df.itertuples():
        rows.append((
            company_ids[r.ticker],
            metric_ids[r.metric],
            r.start.strftime("%Y-%m-%d"),
            r.end.strftime("%Y-%m-%d"),
            int(r.val),
            r.tag,
            r.filed.strftime("%Y-%m-%d"),
    ))
    conn.executemany("INSERT INTO financials VALUES (?, ?, ?, ?, ?, ?, ?)", rows)

    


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
