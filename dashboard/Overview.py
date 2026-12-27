"""Overview page for the Big Tech Finance Data Agent dashboard."""

import pandas as pd
import plotly.express as px
import streamlit as st

import sys
from pathlib import Path as _Path

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from agent.guard import readonly_connection
from config import DB_PATH
from dashboard.style import (
    COLORS,
    NAMES,
    data_note,
    footer,
    hero,
    kpi_strip,
    panel_header,
    sidebar_note,
    takeaways_strip,
)

st.set_page_config(page_title="Finance Data Agent", page_icon="📊", layout="wide")


@st.cache_data
def load_ranking() -> pd.DataFrame:
    """Read the latest-quarter ranking view using a read-only DB connection."""
    conn = readonly_connection(DB_PATH)
    df = pd.read_sql("SELECT * FROM v_latest_rank", conn)
    conn.close()
    df["company"] = df["ticker"].map(NAMES)
    return df


@st.cache_data
def load_newest_filing() -> str:
    """Return the date of the newest SEC filing in the database: the data's as-of date."""
    conn = readonly_connection(DB_PATH)
    newest = conn.execute("SELECT MAX(filed) FROM financials").fetchone()[0]
    conn.close()
    return newest


def build_takeaways(df: pd.DataFrame) -> list[dict]:
    """Compute the headline takeaways directly from v_latest_rank (never hard-coded)."""
    fastest = df.loc[df["yoy_growth_pct"].idxmax()]
    largest = df.loc[df["revenue"].idxmax()]
    top_op = df.loc[df["operating_margin_pct"].idxmax()]
    top_gross = df.loc[df["gross_margin_pct"].idxmax()]

    return [
        {
            "label": "Fastest YoY Growth",
            "value": fastest["company"],
            "metric": f"{fastest['yoy_growth_pct']:+.1f}%",
            "detail": f"Period ended {fastest['period_end']}",
            "color": COLORS[fastest["ticker"]],
        },
        {
            "label": "Largest Revenue",
            "value": largest["company"],
            "metric": f"${largest['revenue'] / 1e9:,.1f}B",
            "detail": f"Period ended {largest['period_end']}",
            "color": COLORS[largest["ticker"]],
        },
        {
            "label": "Top Operating Margin",
            "value": top_op["company"],
            "metric": f"{top_op['operating_margin_pct']:.1f}%",
            "detail": f"Period ended {top_op['period_end']}",
            "color": COLORS[top_op["ticker"]],
        },
        {
            "label": "Top Gross Margin",
            "value": top_gross["company"],
            "metric": f"{top_gross['gross_margin_pct']:.1f}%",
            "detail": f"Period ended {top_gross['period_end']}",
            "color": COLORS[top_gross["ticker"]],
        },
    ]


# Load data and render compact top bar
df = load_ranking()
sidebar_note()

hero(
    "Big Tech Finance Data Agent",
    "Quarterly revenue, growth, and profitability for Apple, Microsoft, Alphabet, Amazon, Meta, and Nvidia.",
    tag="SEC Filings · Latest Quarter",
)
data_note(load_newest_filing(), df["period_end"].min(), df["period_end"].max())

# Row 1: Computed key takeaways strip
takeaways_strip(build_takeaways(df))

# Row 2: All 6 company KPI cards in one grid (6, 3 or 2 across, depending on the space)
kpi_strip(
    [
        {
            "company": row["company"],
            "ticker": row["ticker"],
            "value": f"${row['revenue'] / 1e9:,.1f}B",
            "delta_text": f"{row['yoy_growth_pct']:+.1f}% YoY",
            "is_positive": row["yoy_growth_pct"] >= 0,
            "period_end": str(row["period_end"]),
        }
        for _, row in df.sort_values("revenue", ascending=False).iterrows()
    ]
)

# Row 3: Two key charts side-by-side inside clean bordered cards (no hidden tab space!)
chart_left, chart_right = st.columns(2, gap="medium")

with chart_left:
    with st.container(border=True):
        panel_header("YoY Revenue Growth", "Latest quarter vs. same quarter a year ago (v_latest_rank)")
        fig_growth = px.bar(
            df.sort_values("yoy_growth_pct"),
            x="yoy_growth_pct",
            y="company",
            orientation="h",
            color="ticker",
            color_discrete_map=COLORS,
            text="yoy_growth_pct",
            hover_data={
                "ticker": False,
                "period_end": True,
                "yoy_growth_pct": ":.1f",
                "revenue": ":,.0f",
            },
            labels={
                "yoy_growth_pct": "Growth (%)",
                "company": "",
                "period_end": "Quarter ended",
                "revenue": "Revenue ($)",
            },
            template="plotly_white",
        )
        # Add extra room on the right so the largest bar label (e.g. 103.2%) never clips.
        max_growth = float(df["yoy_growth_pct"].max())
        min_growth = min(0.0, float(df["yoy_growth_pct"].min()))
        fig_growth.update_traces(texttemplate="%{x:.1f}%", textposition="outside", cliponaxis=False)
        fig_growth.update_layout(
            showlegend=False,
            height=350,
            margin=dict(l=0, r=56, t=10, b=4),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(
                range=[min_growth * 1.15, max_growth * 1.2],
                gridcolor="#e2e8f0",
                zerolinecolor="#94a3b8",
            ),
        )
        st.plotly_chart(fig_growth, width="stretch")

with chart_right:
    with st.container(border=True):
        panel_header("Margin Matrix", "Gross vs. operating margin (bubble size = revenue)")
        fig_margins = px.scatter(
            df,
            x="gross_margin_pct",
            y="operating_margin_pct",
            size="revenue",
            size_max=48,
            color="ticker",
            color_discrete_map=COLORS,
            text="company",
            hover_name="company",
            hover_data={
                "ticker": False,
                "period_end": True,
                "gross_margin_pct": ":.1f",
                "operating_margin_pct": ":.1f",
                "revenue": ":,.0f",
            },
            template="plotly_white",
            labels={
                "gross_margin_pct": "Gross margin (%)",
                "operating_margin_pct": "Operating margin (%)",
                "period_end": "Quarter ended",
                "revenue": "Revenue ($)",
            },
        )
        fig_margins.update_traces(textposition="top center", textfont=dict(size=11, color="#0f172a"))
        fig_margins.update_layout(
            showlegend=False,
            height=350,
            margin=dict(l=0, r=16, t=16, b=4),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(gridcolor="#e2e8f0"),
            yaxis=dict(gridcolor="#e2e8f0"),
        )
        st.plotly_chart(fig_margins, width="stretch")

# Row 4: Full summary table right below inside a matching card
with st.container(border=True):
    panel_header("Latest Quarter Breakdown", "All six companies ranked by YoY revenue growth")
    table = df[
        ["company", "ticker", "period_end", "revenue", "yoy_growth_pct", "gross_margin_pct", "operating_margin_pct"]
    ].copy()
    table = table.sort_values("yoy_growth_pct", ascending=False)
    table["revenue"] = (table["revenue"] / 1e9).round(1)
    table.columns = [
        "Company",
        "Ticker",
        "Quarter ended",
        "Revenue ($B)",
        "YoY growth (%)",
        "Gross margin (%)",
        "Operating margin (%)",
    ]
    st.dataframe(table, hide_index=True, width="stretch")

footer()
