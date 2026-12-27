"""Step 2: turn raw SEC JSON into clean quarterly tables and load them into SQLite.

Run:  python scripts/etl.py
Every cleaning decision is explained in docs/cleaning_log.md.

Shape of the raw JSON, for one tag:
    data["facts"]["us-gaap"][TAG]["units"]["USD"] -> list of dicts like
    {"start": "2024-07-01", "end": "2024-09-30", "val": 94930000000,
     "accn": "0000320193-24-000123", "fy": 2025, "fp": "Q4", "form": "10-K", "filed": "2024-11-01",
     "frame": "CY2024Q3"}
The "accn" is the SEC's own number for the filing that the figure is in.
"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import CLEAN_DIR, COMPANIES, DB_PATH, METRIC_TAGS, RAW_DIR, ROOT, SEC_FACTS_PATH  # noqa: E402


def extract(ticker: str) -> pd.DataFrame:
    """Read one company's raw JSON into a long DataFrame:
    columns ticker, metric, tag, start, end, val, accn, fy, fp, form, filed, frame.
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
    """Return one row per ticker, metric and fiscal quarter.

    - Keep only ~3-month periods (80 to 100 days).
    - The same quarter appears in many filings, sometimes under several tags or
      restated later: keep the most recently filed value.
    - A missing Q4 is derived as the 10-K full year minus Q1+Q2+Q3, only when
      all three quarters exist. Otherwise the quarter is left out, not guessed.
    """
    df = df.copy()
    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["filed"] = pd.to_datetime(df["filed"])
    df["days"] = (df["end"] - df["start"]).dt.days
    # One quarter can be filed with two end dates a day apart (Nvidia: 2010-07-31 and
    # 2010-08-01), which would count it twice. Use the end date that most facts give.
    is_quarter = df["days"].between(80, 100)
    df.loc[is_quarter, "end"] = (
        df[is_quarter].groupby(["ticker", "start"])["end"].transform(lambda ends: ends.mode().iloc[0])
    )
    df["days"] = (df["end"] - df["start"]).dt.days
    df=df.sort_values("filed")
    all_facts = df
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
            row["year_start"] = y["start"]
            new_rows.append(row)
    result = pd.concat([quarters, pd.DataFrame(new_rows)], ignore_index=True)
    result = result.sort_values("filed")
    result = result.drop_duplicates(subset=["ticker", "metric", "end"], keep="last")
    return add_filings(result, all_facts)


def add_filings(result: pd.DataFrame, facts: pd.DataFrame) -> pd.DataFrame:
    """Add a "filings" column: which SEC filing each value can be read in.

    A reported quarter has one part. A worked-out Q4 has four: the full year, minus three quarters.
    Several filings can repeat a value, so take the first one that gave the value we stored.
    """
    first_filing = {}
    for fact in facts.itertuples():  # oldest filing first
        key = (fact.ticker, fact.metric, fact.start, fact.end, fact.val)
        first_filing.setdefault(key, fact)
        if fact.form == "10-K":
            first_filing.setdefault((*key, "10-K"), fact)

    def part(sign, fact):
        return {"sign": sign, "part_start": f"{fact.start:%Y-%m-%d}", "part_end": f"{fact.end:%Y-%m-%d}",
                "value_usd": int(fact.val), "accession": fact.accn, "form": fact.form, "filed": f"{fact.filed:%Y-%m-%d}"}

    def reported(row):
        return first_filing[(row.ticker, row.metric, row.start, row.end, row.val)]

    result = result.copy()
    if "year_start" not in result:
        result["year_start"] = pd.NaT
    rows = list(result.itertuples())
    filings = []
    for row in rows:
        if pd.isna(row.year_start):
            filings.append([part(1, reported(row))])
            continue
        others = [r for r in rows if r.ticker == row.ticker and r.metric == row.metric
                  and r.start >= row.year_start and r.end < row.end]
        year_value = row.val + sum(r.val for r in others)
        year = first_filing[(row.ticker, row.metric, row.year_start, row.end, year_value, "10-K")]
        filings.append([part(1, year)] + [part(-1, reported(r)) for r in others])
    result["filings"] = filings
    return result



def load(df: pd.DataFrame, conn: sqlite3.Connection) -> None:
    """Rebuild the tables from sql/schema.sql, insert the cleaned rows, then create the views."""
    conn.executescript(
    "DROP TABLE IF EXISTS filings;"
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
    filing_rows = []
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
        for part in r.filings:
            filing_rows.append((company_ids[r.ticker], metric_ids[r.metric], f"{r.end:%Y-%m-%d}", *part.values()))
    conn.executemany("INSERT INTO financials VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    conn.executemany("INSERT INTO filings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", filing_rows)
    # The views live inside finance.db too, so a rebuilt database needs them created again.
    conn.executescript((ROOT / "sql" / "views.sql").read_text())


def main() -> None:
    raw = pd.concat([extract(t) for t in COMPANIES], ignore_index=True)
    print(f"extracted {len(raw):,} raw facts")
    raw[["ticker", "metric", "tag", "start", "end", "val", "accn", "form", "fp", "filed"]].to_csv(SEC_FACTS_PATH, index=False)
    tidy = clean(raw)
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    tidy.drop(columns=["filings", "year_start"]).to_csv(CLEAN_DIR / "financials_quarterly.csv", index=False)
    with sqlite3.connect(DB_PATH) as conn:
        load(tidy, conn)
    print(f"loaded {len(tidy):,} rows into {DB_PATH.name}")


if __name__ == "__main__":
    main()
