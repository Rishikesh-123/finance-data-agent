"""Links from a figure to the SEC filing it can be read in."""
import pandas as pd
import sqlglot
import streamlit as st
from sqlglot import exp

from agent.guard import readonly_connection
from config import COMPANIES, DB_PATH
from dashboard.answers import company_column, kind_of, short_date
from dashboard.style import NAMES

FILING_NOTE = (
    "Each filing link opens a list of files on sec.gov. Open the first .htm file, "
    "the one whose type matches the link (10-Q or 10-K): that is the report."
)
FIGURES = {
    "revenue": "Revenue",
    "cost_of_revenue": "Cost of revenue",
    "operating_income": "Operating income",
    "net_income": "Net income",
}
# The reported figures that each worked-out column is made from.
MADE_FROM = {
    "gross_margin_pct": {"revenue", "cost_of_revenue"},
    "operating_margin_pct": {"revenue", "operating_income"},
    "op_margin_rank": {"revenue", "operating_income"},
    "yoy_growth_pct": {"revenue"},
    "growth_rank": {"revenue"},
    "revenue_year_ago": {"revenue"},
}


def filing_url(ticker: str, accession: str) -> str:
    """The SEC's page for one filing, with links to the report itself."""
    folder = accession.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{COMPANIES[ticker]}/{folder}/{accession}-index.htm"


@st.cache_data
def load_filings() -> pd.DataFrame:
    """Every stored value with its filings: one row if reported, four if worked out from the full year."""
    conn = readonly_connection(DB_PATH)
    df = pd.read_sql(
        "SELECT ticker, metric_name AS figure, period_end, sign, part_end, value_usd, accession, form, filed "
        "FROM filings JOIN companies USING (company_id) JOIN metrics USING (metric_id) "
        "ORDER BY period_end DESC, ticker, metric_id, sign DESC, part_end",
        conn,
    )
    conn.close()
    return df


def filings_for(quarters: set[tuple[str, str]], figures: set[str]) -> pd.DataFrame:
    """The filings behind some figures, for (ticker, period_end) pairs."""
    df = load_filings()
    wanted = [pair in quarters for pair in zip(df["ticker"], df["period_end"])]
    return df[pd.Series(wanted, index=df.index) & df["figure"].isin(figures)]


def figures_in(sql: str) -> set[str]:
    """Which of the four reported figures a query uses, directly or through a margin or growth column."""
    root = sqlglot.parse_one(sql, read="sqlite")
    names = {column.name.lower() for column in root.find_all(exp.Column)}
    names |= {text.name.lower() for text in root.find_all(exp.Literal) if text.is_string}
    found = names & set(FIGURES)
    for name in names & set(MADE_FROM):
        found |= MADE_FROM[name]
    return found


def filings_for_answer(df: pd.DataFrame, sql: str) -> pd.DataFrame:
    """The filings behind an answer, worked out from the companies and quarter dates in its rows.

    Empty when the rows name no quarters, because then there is no telling which ones were used.
    """
    known = load_filings()[["ticker", "period_end"]].drop_duplicates()
    literals = {text.name for text in sqlglot.parse_one(sql, read="sqlite").find_all(exp.Literal)}
    in_sql = (literals & set(NAMES)) or set(NAMES)
    company = company_column(df)
    dates = [c for c in df.columns if kind_of(c) == "time" and "period_end" in c]
    first = next((c for c in dates if c.startswith(("first", "earliest"))), None)
    last = next((c for c in dates if c.startswith(("last", "latest"))), None) or ("period_end" if "period_end" in dates else None)
    quarters = set()
    for _, row in df.iterrows():
        tickers = {row[company]} & set(NAMES) if company else in_sql
        mine = known[known["ticker"].isin(tickers)]
        if first and last:  # the answer adds up every quarter between two dates
            mine = mine[mine["period_end"].between(str(row[first]), str(row[last]))]
        else:
            mine = mine[mine["period_end"].isin([str(row[c]) for c in dates])]
        quarters |= set(zip(mine["ticker"], mine["period_end"]))
    return filings_for(quarters, figures_in(sql))


def part_name(row) -> str:
    if row.sign == -1:
        return f"minus quarter to {short_date(row.part_end)}"
    return "reported" if row.parts == 1 else "full year"


def show_filings(parts: pd.DataFrame) -> None:
    """A table with one link per filing."""
    parts = parts.assign(parts=parts.groupby(["ticker", "figure", "period_end"])["sign"].transform("size"))
    table = pd.DataFrame(
        {
            "Company": parts["ticker"].map(NAMES),
            # The part after # is only there to give the link its text.
            "Filing": [f"{filing_url(row.ticker, row.accession)}#{row.form}" for row in parts.itertuples()],
            "Figure": parts["figure"].map(FIGURES),
            "Quarter ended": pd.to_datetime(parts["period_end"]),
            "$ million": parts["value_usd"] / 1e6,
            "How it is used": [part_name(row) for row in parts.itertuples()],
            "Filed": pd.to_datetime(parts["filed"]),
        }
    )
    st.caption(FILING_NOTE)
    day = st.column_config.DateColumn(format="MMM D, YYYY")
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "Filing": st.column_config.LinkColumn(display_text=r"#(.+)$"),
            "How it is used": st.column_config.TextColumn(width="medium"),
            "Quarter ended": day,
            "Filed": day,
            "$ million": st.column_config.NumberColumn(format="localized"),
        },
    )
    st.caption(
        "Most companies don't report the fourth quarter on its own, so it is worked out as the full year minus the other three quarters."
    )
