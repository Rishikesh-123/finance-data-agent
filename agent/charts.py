"""Pick and draw a chart for a query result: line for time, bar for categories.

Rule of thumb the code follows:
  * a date/quarter column plus a number  -> line chart (one line per company if a ticker column exists)
  * a text column plus a number          -> bar chart
  * anything else                        -> no chart, the table is enough
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

TIME_COLUMNS = {"period_end", "period_start", "fiscal_year", "quarter", "date"}
MAX_BARS = 30


def _time_column(df: pd.DataFrame):
    for col in df.columns:
        # a time axis only makes sense when there is more than one date to spread out
        if col in TIME_COLUMNS and df[col].nunique() > 1:
            return col
    return None


def _number_columns(df: pd.DataFrame, skip=()):
    return [c for c in df.select_dtypes("number").columns if c not in skip and not c.endswith("_rank")]


def _category_column(df: pd.DataFrame, skip=()):
    for col in df.columns:
        if col not in skip and not pd.api.types.is_numeric_dtype(df[col]):
            return col
    return None


def choose_chart(df: pd.DataFrame) -> str:
    """Return 'line', 'bar' or 'table' (when there's nothing sensible to plot)."""
    if df is None or df.empty or len(df) < 2:
        return "table"
    time_col = _time_column(df)
    numbers = _number_columns(df, skip=(time_col,))
    if not numbers:
        return "table"
    category = _category_column(df, skip=(time_col,))
    # one row per company (each with its own latest date) is a comparison, not a trend
    one_row_each = category is not None and df[category].nunique() == len(df)
    if time_col and not one_row_each:
        return "line"
    if category and len(df) <= MAX_BARS:
        return "bar"
    return "table"


def _scale(series: pd.Series):
    """Turn big dollar amounts into billions so the axis is readable."""
    if series.abs().max() >= 1e8:
        return series / 1e9, " (USD billions)"
    return series, ""


def draw(df: pd.DataFrame, kind: str, out_path) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    time_col = _time_column(df)
    numbers = _number_columns(df, skip=(time_col,))

    if kind == "line":
        data = df.copy()
        data[time_col] = pd.to_datetime(data[time_col], errors="coerce")
        data = data.sort_values(time_col)
        category = _category_column(data, skip=(time_col,))
        value = numbers[0]
        values, suffix = _scale(data[value])
        data[value] = values
        if category:
            for name, group in data.groupby(category):
                ax.plot(group[time_col], group[value], marker="o", markersize=3, label=name)
            ax.legend()
        else:
            for col in numbers[:3]:
                shown, suffix = _scale(data[col])
                ax.plot(data[time_col], shown, marker="o", markersize=3, label=col)
            if len(numbers) > 1:
                ax.legend()
        ax.set_xlabel("Quarter end")
        ax.set_ylabel(value + suffix)
        ax.set_title(f"{value} over time")
    elif kind == "bar":
        category = _category_column(df, skip=(time_col,))
        value = numbers[0]
        values, suffix = _scale(df[value])
        ax.bar(df[category].astype(str), values)
        ax.set_xlabel(category)
        ax.set_ylabel(value + suffix)
        ax.set_title(f"{value} by {category}")
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    else:
        plt.close(fig)
        raise ValueError(f"nothing to draw for kind={kind!r}")

    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
