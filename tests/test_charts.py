"""Tests for chart choice: line for time, bar for categories, table otherwise."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.charts import choose_chart, draw  # noqa: E402


def test_time_series_gets_a_line():
    df = pd.DataFrame({"ticker": ["AAPL"] * 3, "period_end": ["2025-03-29", "2025-06-28", "2025-09-27"], "revenue": [1.0, 2.0, 3.0]})
    assert choose_chart(df) == "line"


def test_categories_get_a_bar():
    df = pd.DataFrame({"ticker": ["AAPL", "MSFT", "NVDA"], "yoy_growth_pct": [11.7, 18.8, 103.2]})
    assert choose_chart(df) == "bar"


def test_single_row_or_empty_is_just_a_table():
    assert choose_chart(pd.DataFrame({"ticker": ["AAPL"], "revenue": [1]})) == "table"
    assert choose_chart(pd.DataFrame()) == "table"


def test_draw_writes_a_png(tmp_path):
    df = pd.DataFrame({"ticker": ["AAPL", "MSFT"], "revenue": [114477000000, 92279000000]})
    out = tmp_path / "chart.png"
    draw(df, choose_chart(df), out)
    assert out.exists() and out.stat().st_size > 1000


def test_one_date_for_every_company_is_a_bar_not_a_line():
    # "latest quarter" answers have a period_end column, but only one date each
    df = pd.DataFrame({"ticker": ["AAPL", "MSFT"], "period_end": ["2026-09-26", "2026-09-26"], "yoy_growth_pct": [11.7, 18.8]})
    assert choose_chart(df) == "bar"


def test_one_row_per_company_with_different_dates_is_a_bar():
    df = pd.DataFrame({"ticker": ["AAPL", "MSFT"], "period_end": ["2026-09-26", "2026-09-30"], "yoy_growth_pct": [11.7, 18.8]})
    assert choose_chart(df) == "bar"
