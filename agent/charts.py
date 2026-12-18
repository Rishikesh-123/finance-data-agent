"""Pick and draw a chart for a query result: line for time, bar for categories.

TODO (you): implement choose_chart and draw.
"""
import pandas as pd

TIME_COLUMNS = {"period_end", "fiscal_year", "quarter", "date"}


def choose_chart(df: pd.DataFrame) -> str:
    """Return 'line', 'bar' or 'table' (when there's nothing sensible to plot)."""
    raise NotImplementedError


def draw(df: pd.DataFrame, kind: str, out_path) -> None:
    raise NotImplementedError
