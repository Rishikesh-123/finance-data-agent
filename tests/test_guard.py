"""Tests for the SQL guard. These are written for you; make them pass."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.guard import UnsafeSQLError, readonly_connection, validate_sql  # noqa: E402


@pytest.mark.parametrize("sql", [
    "SELECT * FROM financials",
    "select ticker, revenue from v_revenue_by_quarter where fiscal_year = 2025",
    "WITH r AS (SELECT * FROM financials) SELECT * FROM r",
])
def test_allows_plain_selects(sql):
    assert "limit" in validate_sql(sql).lower()


@pytest.mark.parametrize("sql", [
    "DROP TABLE financials",
    "DELETE FROM financials",
    "UPDATE financials SET value_usd = 0",
    "INSERT INTO companies VALUES (1, 'X')",
    "SELECT 1; DROP TABLE financials",
    "ATTACH DATABASE 'x.db' AS x",
    "PRAGMA writable_schema = 1",
    "WITH d AS (DELETE FROM financials RETURNING *) SELECT * FROM d",
    "",
])
def test_rejects_anything_else(sql):
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


def test_caps_existing_limit():
    out = validate_sql("SELECT * FROM financials LIMIT 100000", row_limit=50)
    assert "100000" not in out


def test_readonly_connection_blocks_writes(tmp_path):
    db = tmp_path / "t.db"
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE t (x INT)")
    conn = readonly_connection(db)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("INSERT INTO t VALUES (1)")


def test_keeps_a_smaller_limit():
    out = validate_sql("SELECT * FROM financials LIMIT 5", row_limit=50)
    assert out.endswith("LIMIT 5")