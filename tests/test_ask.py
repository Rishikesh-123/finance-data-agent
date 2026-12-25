"""Tests the agent's flow without calling the model: we swap generate_sql for a fake."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import ask  # noqa: E402
from agent.guard import UnsafeSQLError  # noqa: E402
from config import DB_PATH  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="run scripts/etl.py and load views first")


def test_safe_query_returns_a_table(monkeypatch, tmp_path):
    monkeypatch.setattr(ask, "generate_sql", lambda q, **kw: "SELECT ticker, revenue FROM v_latest_rank ORDER BY revenue DESC")
    sql, table, chart = ask.answer("who is biggest?", chart_path=tmp_path / "c.png")
    assert list(table.columns) == ["ticker", "revenue"] and len(table) == 6
    assert chart is not None and chart.exists()


def test_dangerous_query_from_the_model_is_blocked(monkeypatch):
    monkeypatch.setattr(ask, "generate_sql", lambda q, **kw: "DROP TABLE financials")
    with pytest.raises(UnsafeSQLError):
        ask.answer("please delete everything")


def test_bad_sql_is_fixed_once_using_the_error_message(monkeypatch, tmp_path):
    calls = []

    def fake(question, error=None, previous_sql=None):
        calls.append(error)
        return "SELECT nope FROM v_latest_rank" if error is None else "SELECT ticker FROM v_latest_rank"

    monkeypatch.setattr(ask, "generate_sql", fake)
    _, table, _ = ask.answer("tickers?", chart_path=tmp_path / "c.png")
    assert len(table) == 6 and calls[0] is None and calls[1] is not None


def test_schema_text_lists_the_views():
    text = ask.schema_text()
    assert "v_growth" in text and "CREATE TABLE financials" in text
