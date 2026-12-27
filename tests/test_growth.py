"""Check that year-over-year growth compares with the quarter one year earlier, by date."""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.guard import readonly_connection  # noqa: E402
from config import DB_PATH  # noqa: E402
from scripts.etl import clean  # noqa: E402


@pytest.fixture
def conn():
    connection = readonly_connection(DB_PATH)
    yield connection
    connection.close()


def growth(conn, ticker, period_end):
    query = "SELECT yoy_growth_pct FROM v_growth WHERE ticker = ? AND period_end = ?"
    return conn.execute(query, (ticker, period_end)).fetchone()[0]


def test_growth_is_right_next_to_a_missing_quarter(conn):
    assert growth(conn, "META", "2012-09-30") == 32.3  # checked in the SEC filing; it used to say 41.0


def test_growth_is_empty_when_the_year_ago_quarter_is_missing(conn):
    assert growth(conn, "META", "2012-12-31") is None


def test_every_comparison_is_about_one_year(conn):
    days = [row[0] for row in conn.execute(
        "SELECT julianday(period_end) - julianday(year_ago_period_end) FROM v_growth "
        "WHERE year_ago_period_end IS NOT NULL"
    )]
    assert len(days) > 350
    assert min(days) >= 350 and max(days) <= 380


def test_no_quarter_is_counted_twice(conn):
    close_together = conn.execute(
        "SELECT a.ticker, a.period_end, b.period_end FROM v_quarterly a JOIN v_quarterly b "
        "ON a.ticker = b.ticker AND a.period_end < b.period_end "
        "AND julianday(b.period_end) - julianday(a.period_end) < 80"
    ).fetchall()
    assert close_together == []
    rows, quarters = conn.execute("SELECT COUNT(*), COUNT(DISTINCT ticker || period_end) FROM v_growth").fetchone()
    assert rows == quarters


def test_database_has_the_views_from_views_sql(conn):
    fresh = sqlite3.connect(":memory:")
    fresh.executescript((ROOT / "sql" / "schema.sql").read_text())
    fresh.executescript((ROOT / "sql" / "views.sql").read_text())
    query = "SELECT name, sql FROM sqlite_master WHERE type = 'view' ORDER BY name"
    assert conn.execute(query).fetchall() == fresh.execute(query).fetchall()
    fresh.close()


def test_clean_joins_two_end_dates_of_one_quarter():
    def fact(end, filed):
        return {"ticker": "NVDA", "metric": "revenue", "tag": "Revenues", "start": "2010-05-03", "end": end,
                "val": 811208000, "accn": f"filed-{filed}", "form": "10-Q", "fp": "Q2", "filed": filed}

    facts = [fact("2010-08-01", "2010-08-30"), fact("2010-08-01", "2011-08-25"), fact("2010-07-31", "2012-03-13")]
    result = clean(pd.DataFrame(facts))
    assert [f"{end:%Y-%m-%d}" for end in result["end"]] == ["2010-08-01"]
    assert result["filings"].iloc[0][0]["accession"] == "filed-2010-08-30"  # the first filing with this value
