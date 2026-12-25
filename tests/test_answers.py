"""Answers compared with revenue figures the companies published (see the note below).

Where these numbers come from, honestly: I (Claude) wrote the revenue figures
below from memory of the companies' published earnings releases. I have NOT
looked them up live, so treat them as "probably right" until you check them.
TODO (Rishi): open at least one of these filings on sec.gov, confirm the number
yourself, and then you can truthfully say it was hand-checked. A match with our
database is good evidence the cleaning and views did not distort the SEC data,
but it is only as trustworthy as these recalled figures.

Tolerance: META and similar Q4 quarters are derived (full-year total minus three
quarters), so they can differ from the press release by $1 million of rounding.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DB_PATH  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="run scripts/etl.py and load views first")

# (ticker, quarter end, revenue in USD millions as published)
PUBLISHED_REVENUE = [
    ("AAPL", "2023-12-30", 119_575),   # Apple Q1 FY2024
    ("MSFT", "2023-12-31", 62_020),    # Microsoft Q2 FY2024
    ("NVDA", "2023-10-29", 18_120),    # Nvidia Q3 FY2024
    ("AMZN", "2023-12-31", 169_961),   # Amazon Q4 2023 (derived Q4)
    ("GOOGL", "2023-12-31", 86_310),   # Alphabet Q4 2023 (derived Q4)
    ("META", "2023-12-31", 40_111),    # Meta Q4 2023 (derived Q4, may be $1M off)
    ("AAPL", "2026-09-26", 114_477),   # Apple Q4 FY2026, also worked out by hand
]


@pytest.fixture(scope="module")
def conn():
    c = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    yield c
    c.close()


@pytest.mark.parametrize("ticker,period_end,millions", PUBLISHED_REVENUE)
def test_revenue_matches_published_number(conn, ticker, period_end, millions):
    (value,) = conn.execute(
        "SELECT revenue FROM v_revenue_by_quarter WHERE ticker = ? AND period_end = ?",
        (ticker, period_end),
    ).fetchone()
    assert abs(value / 1_000_000 - millions) <= 1


def test_apple_margins_match_hand_calculation(conn):
    # (114,477 - 59,657) / 114,477 = 47.9%   and   35,631 / 114,477 = 31.1%
    gross, operating = conn.execute(
        "SELECT gross_margin_pct, operating_margin_pct FROM v_margins WHERE ticker='AAPL' AND period_end='2026-09-26'"
    ).fetchone()
    assert (gross, operating) == (47.9, 31.1)


def test_apple_growth_matches_hand_calculation(conn):
    # (114,477 - 102,466) / 102,466 = 11.7%
    (growth,) = conn.execute(
        "SELECT yoy_growth_pct FROM v_growth WHERE ticker='AAPL' AND period_end='2026-09-26'"
    ).fetchone()
    assert growth == 11.7


def test_all_views_have_the_same_number_of_rows(conn):
    counts = {
        v: conn.execute(f"SELECT COUNT(*) FROM {v}").fetchone()[0]
        for v in ("v_revenue_by_quarter", "v_quarterly", "v_margins", "v_growth")
    }
    assert set(counts.values()) == {405}, counts
