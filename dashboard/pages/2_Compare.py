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
from dashboard.style import COLORS, NAMES, footer, hero, panel_header, sidebar_note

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
    "YoY revenue growth (%)": {
        "view": "v_growth",
        "column": "yoy_growth_pct",
        "y_label": "YoY revenue growth (%)",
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
    "Choose companies, a metric, and a year range to compare quarterly trends from finance.db.",
    tag="Trend Explorer",
)

# Compact single-row filter bar inside a white card
with st.container(border=True):
    f1, f2, f3 = st.columns([2.2, 1.1, 1.3], vertical_alignment="bottom")
    with f1:
        selected_tickers = st.multiselect(
            "Companies",
            options=list(NAMES.keys()),
            default=list(NAMES.keys()),
            format_func=lambda t: f"{NAMES[t]} ({t})",
        )
    with f2:
        metric_label = st.selectbox("Metric", options=list(METRICS.keys()))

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

# Chart card
with st.container(border=True):
    panel_header(
        f"{metric_label} ({year_range[0]}–{year_range[1]})",
        f"SQL view: {cfg['view']} · Column: {cfg['column']}",
    )
    company_colors = {NAMES[t]: COLORS[t] for t in COLORS}
    fig = px.line(
        filtered,
        x="period_dt",
        y="display_value",
        color="company",
        color_discrete_map=company_colors,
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
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
        xaxis=dict(gridcolor="#e2e8f0"),
        yaxis=dict(gridcolor="#e2e8f0", zerolinecolor="#94a3b8"),
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Note: YoY growth figures can be off for about a year after a missing quarter "
        "in the SEC data. See the **About** page for details."
    )

# Summary table card with CSV download button aligned in the header row
with st.container(border=True):
    t_head, t_btn = st.columns([3, 1], vertical_alignment="center")
    with t_head:
        panel_header("Summary Table", "Stats calculated across the selected year window")

    summary_rows = []
    for ticker in selected_tickers:
        sub = filtered[filtered["ticker"] == ticker]
        if sub.empty:
            continue
        latest = sub.iloc[-1]
        summary_rows.append(
            {
                "Company": NAMES[ticker],
                "Ticker": ticker,
                "Latest quarter": latest["period_end"],
                f"Latest {metric_label}": round(float(latest["display_value"]), 1),
                "Average": round(float(sub["display_value"].mean()), 1),
                "Low": round(float(sub["display_value"].min()), 1),
                "High": round(float(sub["display_value"].max()), 1),
                "Quarters": len(sub),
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

    st.dataframe(summary_df, hide_index=True, width="stretch")

footer()
