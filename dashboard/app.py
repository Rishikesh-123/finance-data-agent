import pandas as pd
import plotly.express as px
import streamlit as st

from agent.guard import readonly_connection
from config import DB_PATH
from dashboard.style import COLORS, NAMES, hero

st.set_page_config(page_title="Finance Data Agent", page_icon="📊", layout="wide")


@st.cache_data
def load_ranking() -> pd.DataFrame:
    conn = readonly_connection(DB_PATH)
    df = pd.read_sql("SELECT * FROM v_latest_rank", conn)
    conn.close()
    df["company"] = df["ticker"].map(NAMES)
    return df


df = load_ranking()

hero(
    "Big Tech Finance Agent",
    "Ask questions about Apple, Microsoft, Alphabet, Amazon, Meta and Nvidia "
    "in plain English. Built on SEC filings.",
)

for col, (_, row) in zip(st.columns(6), df.iterrows()):
    col.metric(
        row["company"],
        f"${row['revenue'] / 1e9:,.1f}B",
        f"{row['yoy_growth_pct']:+.1f}% vs last year",
    )

st.write("")
tab_growth, tab_margins, tab_table = st.tabs(["Growth", "Margins", "Table"])

with tab_growth:
    fig = px.bar(
        df.sort_values("yoy_growth_pct"),
        x="yoy_growth_pct", y="company", orientation="h",
        color="ticker", color_discrete_map=COLORS,
        text="yoy_growth_pct",
        labels={"yoy_growth_pct": "Revenue growth vs. last year (%)", "company": ""},
        template="plotly_white",
    )
    fig.update_traces(texttemplate="%{x:.1f}%", textposition="outside")
    fig.update_layout(showlegend=False, height=380, margin=dict(l=0, r=20, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)

with tab_margins:
    fig = px.scatter(
        df, x="gross_margin_pct", y="operating_margin_pct",
        size="revenue", size_max=60, color="ticker", color_discrete_map=COLORS,
        text="company", template="plotly_white",
        labels={"gross_margin_pct": "Gross margin (%)",
                "operating_margin_pct": "Operating margin (%)"},
    )
    fig.update_traces(textposition="top center")
    fig.update_layout(showlegend=False, height=420, margin=dict(l=0, r=20, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Bubble size = revenue. Further up and to the right means more profitable.")

with tab_table:
    table = df[["company", "period_end", "revenue", "yoy_growth_pct",
                "gross_margin_pct", "operating_margin_pct"]].copy()
    table["revenue"] = (table["revenue"] / 1e9).round(1)
    table.columns = ["Company", "Quarter ended", "Revenue ($B)",
                     "Growth vs. last year (%)", "Gross margin (%)", "Operating margin (%)"]
    st.dataframe(table, hide_index=True, use_container_width=True)