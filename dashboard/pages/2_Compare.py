"""Compare page: interactive line charts over time using views in sql/views.sql."""

import pandas as pd
import plotly.express as px
import streamlit as st

import sys
from pathlib import Path as _Path

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

from agent.guard import readonly_connection
from config import DB_PATH
from dashboard.filings import MADE_FROM, filings_for, show_filings
from dashboard.style import NAME_COLORS, NAMES, footer, hero, panel, panel_header, show_chart, sidebar_note

st.set_page_config(page_title="Compare companies", page_icon="📈", layout="wide")

# Map each user-friendly metric option to its SQL view and column in sql/views.sql.
METRICS = {
    "Revenue ($B)": {
        "view": "v_quarterly",
        "column": "revenue",
        "y_label": "Quarterly revenue ($B)",
        "scale": 1e9,
        "format": ":.1f",
    },
    "Revenue growth vs a year ago (%)": {
        "view": "v_growth",
        "column": "yoy_growth_pct",
        "y_label": "Revenue growth vs a year ago (%)",
        "scale": 1.0,
        "format": ":.1f",
    },
    "Gross margin (%)": {
        "view": "v_margins",
        "column": "gross_margin_pct",
        "y_label": "Gross margin (%)",
        "scale": 1.0,
        "format": ":.1f",
    },
    "Operating margin (%)": {
        "view": "v_margins",
        "column": "operating_margin_pct",
        "y_label": "Operating margin (%)",
        "scale": 1.0,
        "format": ":.1f",
    },
}


@st.cache_data
def load_view(view_name: str) -> pd.DataFrame:
    """Load one SQL view read-only and add readable company names and year."""
    allowed_views = {"v_quarterly", "v_growth", "v_margins"}
    if view_name not in allowed_views:
        raise ValueError(f"Unsupported view: {view_name}")

    conn = readonly_connection(DB_PATH)
    df = pd.read_sql(f"SELECT * FROM {view_name} ORDER BY period_end", conn)
    conn.close()

    df["company"] = df["ticker"].map(NAMES)
    df["period_dt"] = pd.to_datetime(df["period_end"])
    df["year"] = df["period_dt"].dt.year
    return df


sidebar_note()

hero(
    "Compare companies",
    "Pick companies, a figure and the years, and see how each one moved, quarter by quarter.",
    tag="Trends",
)

with panel("filters"):
    # The companies get a row of their own, so no name is cut off.
    selected_tickers = st.pills(
        "Companies",
        options=list(NAMES),
        default=list(NAMES),
        format_func=NAMES.get,
        selection_mode="multi",
    )
    f2, f3 = st.columns(2, gap="large")
    with f2:
        metric_label = st.selectbox("Figure", options=list(METRICS))

    cfg = METRICS[metric_label]
    raw_df = load_view(cfg["view"])
    col_name = cfg["column"]
    metric_df = raw_df.dropna(subset=[col_name]).copy()
    metric_df["display_value"] = (metric_df[col_name] / cfg["scale"]).round(1)

    min_year = int(metric_df["year"].min())
    max_year = int(metric_df["year"].max())
    default_start = max(min_year, min(2016, max_year))

    with f3:
        year_range = st.slider(
            "Year range",
            min_value=min_year,
            max_value=max_year,
            value=(default_start, max_year),
        )

if not selected_tickers:
    st.warning("Select at least one company to plot the chart.")
    footer()
    st.stop()

filtered = metric_df[
    (metric_df["ticker"].isin(selected_tickers))
    & (metric_df["year"] >= year_range[0])
    & (metric_df["year"] <= year_range[1])
].sort_values(["ticker", "period_dt"])

if filtered.empty:
    st.info("No data available for this selection.")
    footer()
    st.stop()

with panel("chart"):
    panel_header(
        f"{metric_label} ({year_range[0]}–{year_range[1]})",
        "One point per quarter",
    )
    fig = px.line(
        filtered,
        x="period_dt",
        y="display_value",
        color="company",
        color_discrete_map=NAME_COLORS,
        markers=True,
        hover_data={
            "period_dt": False,
            "period_end": True,
            "display_value": cfg["format"],
        },
        labels={
            "period_dt": "Quarter ended",
            "period_end": "Period end",
            "display_value": cfg["y_label"],
            "company": "Company",
        },
        template="plotly_white",
    )
    fig.update_traces(line=dict(width=2.3), marker=dict(size=4.5))
    fig.update_layout(
        height=420,
        hovermode="x unified",
        margin=dict(l=0, r=16, t=14, b=4),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
    )
    show_chart(fig, key="chart_compare")
    st.caption(
        "Growth is left out where the filings lack the quarter one year earlier. See the **About** page for details."
    )

# Summary table card with CSV download button aligned in the header row
with panel("summary"):
    t_head, t_btn = st.columns([3, 1], vertical_alignment="center")
    with t_head:
        panel_header("Summary", "Worked out over the years you picked")

    summary_rows = []
    for ticker in selected_tickers:
        sub = filtered[filtered["ticker"] == ticker]
        if sub.empty:
            continue
        latest = sub.iloc[-1]
        summary_rows.append(
            {
                "Company": NAMES[ticker],
                f"Latest {metric_label}": round(float(latest["display_value"]), 1),
                "Average": round(float(sub["display_value"].mean()), 1),
                "Low": round(float(sub["display_value"].min()), 1),
                "High": round(float(sub["display_value"].max()), 1),
                "Quarters": len(sub),
                "Latest quarter": latest["period_dt"],
            }
        )

    summary_df = pd.DataFrame(summary_rows).sort_values(f"Latest {metric_label}", ascending=False)

    export_cols = ["ticker", "company", "period_end", "display_value"]
    csv_bytes = filtered[export_cols].rename(columns={"display_value": metric_label}).to_csv(index=False).encode("utf-8")
    with t_btn:
        st.download_button(
            "Download CSV",
            data=csv_bytes,
            file_name=f"compare_{cfg['column']}_{year_range[0]}_{year_range[1]}.csv",
            mime="text/csv",
            width="stretch",
        )

    st.dataframe(
        summary_df,
        hide_index=True,
        width="stretch",
        column_config={"Latest quarter": st.column_config.DateColumn(format="MMM D, YYYY")},
    )
    with st.expander("See the SEC filing behind each figure"):
        quarters = set(zip(filtered["ticker"], filtered["period_end"]))
        if "year_ago_period_end" in filtered:  # growth also uses the quarter a year earlier
            quarters |= set(zip(filtered["ticker"], filtered["year_ago_period_end"]))
        show_filings(filings_for(quarters, MADE_FROM.get(col_name, {col_name})))

footer()
