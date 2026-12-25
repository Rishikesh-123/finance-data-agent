"""Pick and draw a chart for a query result: line for time, bar for categories.

TODO (you): implement choose_chart and draw.
"""
import pandas as pd
import matplotlib

matplotlib.use("Agg")  # draw to a file, no pop-up window
import matplotlib.pyplot as plt

TIME_COLUMNS = {"period_end", "fiscal_year", "quarter", "date"}


def choose_chart(df: pd.DataFrame) -> str:
    """Return 'line', 'bar' or 'table' (when there's nothing sensible to plot)."""
    if len(df) < 2:
        return "table"
    numeric = list(df.select_dtypes("number").columns)
    if not numeric:
        return "table"
    time_cols = [c for c in df.columns if c in TIME_COLUMNS]
    label_cols = [c for c in df.columns if c not in numeric and c not in TIME_COLUMNS]
    # a label that is different on every row = one row per company -> compare bars
    if any(df[c].nunique() == len(df) for c in label_cols):
        return "bar"
    if time_cols and df[time_cols[0]].nunique() > 1:
        return "line"
    return "bar"


def draw(df: pd.DataFrame, kind: str, out_path) -> None:
    numeric_cols = list(df.select_dtypes("number").columns)
    value = numeric_cols[-1]  # the AI usually puts the answer last
    time_cols = [c for c in df.columns if c in TIME_COLUMNS]
    label_cols = [c for c in df.columns if c not in numeric_cols and c not in TIME_COLUMNS]
    if kind == "line":
        x = time_cols[0]
    else:
        x = label_cols[0] if label_cols else next(c for c in df.columns if c not in numeric_cols)

    fig, ax = plt.subplots(figsize=(8, 4))
    if kind == "line":
        ax.plot(df[x], df[value], marker="o")
    else:
        ax.bar(df[x], df[value])
    ax.set_title(value)
    ax.set_xlabel(x)
    ax.set_ylabel(value)
    fig.autofmt_xdate()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
