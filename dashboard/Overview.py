"""Overview page for the Big Tech Finance Data Agent dashboard."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import sys
from pathlib import Path as _Path

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from agent.guard import readonly_connection
from config import DB_PATH
from dashboard.filings import FILING_NOTE, filing_url, filings_for
from dashboard.style import (
    COLORS,
    NAMES,
    data_note,
    footer,
    headline,
    hero,
    kpi_strip,
    nice_date,
    panel,
    panel_header,
    show_chart,
    sidebar_note,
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


def build_headline(df: pd.DataFrame) -> str:
    """Say who leads, worked out from the data each time (never hard-coded)."""
    largest = df.loc[df["revenue"].idxmax()]
    fastest = df.loc[df["yoy_growth_pct"].idxmax()]
    top_margin = df.loc[df["operating_margin_pct"].idxmax()]
    return (
        f"{largest['company']} has the most revenue, ${largest['revenue'] / 1e9:,.1f} billion in its latest quarter. "
        f"{fastest['company']} is growing fastest, {'up' if fastest['yoy_growth_pct'] >= 0 else 'down'} "
        f"{abs(fastest['yoy_growth_pct']):.1f}% on a year earlier. "
        f"{top_margin['company']} keeps the most of its revenue as operating profit, "
        f"{top_margin['operating_margin_pct']:.1f}%."
    )


def build_dates_note(df: pd.DataFrame, newest_filing: str) -> str:
    """Say how fresh the data is, and name any company whose quarter ended weeks away from the rest."""
    ends = pd.to_datetime(df["period_end"])
    odd = (ends - ends.median()).abs() > pd.Timedelta(days=14)
    first, last = df.loc[~odd, "period_end"].min(), df.loc[~odd, "period_end"].max()
    note = f"Data as of {nice_date(newest_filing)}, the newest filing loaded. "
    note += f"Latest quarters ended {nice_date(first)} to {nice_date(last)}"
    for _, row in df[odd].iterrows():
        note += f", except {row['company']}'s, which ended {nice_date(row['period_end'])}"
    return note + ("." if not odd.any() else ", so the periods don't match exactly.")


def latest_filings(ticker: str, period_end: str) -> list[tuple[str, str]]:
    """The filings behind one card, newest first."""
    parts = filings_for({(ticker, period_end)}, {"revenue", "cost_of_revenue", "operating_income"})
    parts = parts.drop_duplicates("accession").sort_values("filed", ascending=False)
    return [(row.form, filing_url(ticker, row.accession)) for row in parts.itertuples()]


df = load_ranking()
sidebar_note()

hero(
    "Big Tech Finance Data Agent",
    "How much six big companies sell, how fast they grow, and how much of it they keep as profit.",
    tag="Latest quarter",
)
data_note(build_dates_note(df, load_newest_filing()))
headline(build_headline(df))

# One card per company, with all its figures. This is the only place that lists them all.
kpi_strip(
    [
        {
            "company": row["company"],
            "ticker": row["ticker"],
            "value": f"${row['revenue'] / 1e9:,.1f}B",
            "delta_text": f"{row['yoy_growth_pct']:+.1f}% in a year",
            "is_positive": row["yoy_growth_pct"] >= 0,
            "lines": [
                ("Gross margin", f"{row['gross_margin_pct']:.1f}%"),
                ("Operating margin", f"{row['operating_margin_pct']:.1f}%"),
            ],
            "filings": latest_filings(row["ticker"], row["period_end"]),
        }
        for _, row in df.sort_values("revenue", ascending=False).iterrows()
    ]
)

data_note(FILING_NOTE)

# The CSS puts these under each other when the page is too narrow for two readable charts.
with st.container(key="chart_pair"):
    chart_left, chart_right = st.columns(2, gap="medium")

with chart_left:
    with panel("growth"):
        panel_header("Revenue growth", "Latest quarter compared with the same quarter a year earlier")
        fig_growth = px.bar(
            df.sort_values("yoy_growth_pct"),
            x="yoy_growth_pct",
            y="company",
            orientation="h",
            color="ticker",
            color_discrete_map=COLORS,
            hover_data={"ticker": False, "period_end": True, "yoy_growth_pct": ":.1f"},
            labels={"yoy_growth_pct": "Growth (%)", "company": "", "period_end": "Quarter ended"},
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
            xaxis_range=[min_growth * 1.15, max_growth * 1.2],
            # Draw the companies in the sorted order, not grouped by colour.
            yaxis=dict(showgrid=False, categoryorder="array", categoryarray=df.sort_values("yoy_growth_pct")["company"]),
        )
        show_chart(fig_growth, key="chart_growth")

with chart_right:
    with panel("margins"):
        panel_header("Profit margins", "Gross: after product costs. Operating: after running costs too.")
        by_margin = df.sort_values("operating_margin_pct")
        fig_margins = go.Figure()
        for _, row in by_margin.iterrows():
            fig_margins.add_trace(
                go.Scatter(
                    x=[row["operating_margin_pct"], row["gross_margin_pct"]],
                    y=[row["company"]] * 2,
                    mode="lines",
                    line=dict(color="#cbd5e1", width=3),
                    showlegend=False,
                    hoverinfo="skip",
                )
            )
        for name, column, color, side in (
            ("Operating margin", "operating_margin_pct", "#0f172a", "middle left"),
            ("Gross margin", "gross_margin_pct", "#2563eb", "middle right"),
        ):
            fig_margins.add_trace(
                go.Scatter(
                    x=by_margin[column],
                    y=by_margin["company"],
                    mode="markers+text",
                    name=name,
                    marker=dict(color=color, size=12),
                    text=[f"{value:.1f}%" for value in by_margin[column]],
                    textposition=side,
                    cliponaxis=False,  # never cut a digit off a label: 13.9% must not read 3.9%
                    hovertemplate="%{y}: %{x:.1f}%<extra>" + name + "</extra>",
                )
            )
        fig_margins.update_layout(
            template="plotly_white",
            height=350,
            margin=dict(l=0, r=8, t=10, b=4),
            legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0),
            # Start below zero, so the label left of a small margin fits on a phone.
            xaxis=dict(
                range=[min(0.0, by_margin["operating_margin_pct"].min()) - 14, 108],
                title="% of revenue",
                tickvals=[0, 25, 50, 75, 100],
            ),
            yaxis_showgrid=False,
        )
        show_chart(fig_margins, key="chart_margins")

footer()
