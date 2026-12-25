"""Runs every query in sql/quality_checks.sql against finance.db.

Healthy data returns zero rows. The one exception is missing_quarters: each company
has one quarter missing in the SEC data, so 6 rows (one per company) are expected,
and we assert exactly that, so a NEW gap would fail the test.
"""
import re
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DB_PATH, ROOT  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="run scripts/etl.py and load views first")

EXPECTED_ROWS = {"missing_quarters": 6}


def _checks():
    text = (ROOT / "sql" / "quality_checks.sql").read_text()
    return re.findall(r"-- name: (\w+)\n(.*?;)", text, re.S)


@pytest.mark.parametrize("name,sql", _checks())
def test_quality_check(name, sql):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    rows = conn.execute(sql).fetchall()
    assert len(rows) == EXPECTED_ROWS.get(name, 0), f"{name} returned {rows[:5]}"


def test_known_gaps_are_one_per_company():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    name, sql = [c for c in _checks() if c[0] == "missing_quarters"][0]
    tickers = [r[0] for r in conn.execute(sql).fetchall()]
    assert sorted(tickers) == ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA"]
