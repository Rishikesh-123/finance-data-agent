"""About page: data source, Q4 calculation, database coverage, and honest limits."""

import json
from datetime import date

import pandas as pd
import streamlit as st

import sys
from pathlib import Path as _Path

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

from agent.guard import readonly_connection
from config import DB_PATH
from dashboard.style import GITHUB_URL, NAMES, footer, hero, nice_date, panel, panel_header, section_heading, sidebar_note

st.set_page_config(page_title="About", page_icon="ℹ️", layout="wide")


@st.cache_data
def load_coverage() -> pd.DataFrame:
    """Query actual date ranges and quarter counts directly from finance.db."""
    conn = readonly_connection(DB_PATH)
    df = pd.read_sql(
        """
        SELECT
            ticker,
            MIN(period_end) AS first_quarter,
            MAX(period_end) AS latest_quarter,
            COUNT(*) AS quarters
        FROM v_quarterly
        GROUP BY ticker
        ORDER BY ticker
        """,
        conn,
    )
    conn.close()
    df["company"] = df["ticker"].map(NAMES)
    return df


@st.cache_data
def load_scores() -> list[dict]:
    """Work out the accuracy score of every saved test run, newest first."""
    folder = _Path(__file__).resolve().parents[2] / "tests" / "accuracy"
    questions = {q["id"]: q["question"] for q in json.loads((folder / "questions.json").read_text(encoding="utf-8"))}
    notes = json.loads((folder / "results" / "notes.json").read_text(encoding="utf-8"))
    scores = []
    for path in sorted((folder / "results").glob("run-*.json"), reverse=True):
        results = json.loads(path.read_text(encoding="utf-8"))["results"]
        wrong = [result["id"] for result in results if not result["passed"]]
        day = path.stem.split("-")[1]
        scores.append(
            {
                "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
                "right": len(results) - len(wrong),
                "answers": len(results),
                "questions": len({result["id"] for result in results}),
                "misses": [
                    f"*{questions[number]}* Wrong {wrong.count(number)} of {sum(r['id'] == number for r in results)} "
                    f"times. {notes.get(path.stem, {}).get(str(number), '')}"
                    for number in sorted(set(wrong))
                ],
            }
        )
    return scores


sidebar_note()

hero(
    "About this project",
    "Where the numbers come from, how they are worked out, and what they can't tell you.",
    tag="How it works",
)

coverage = load_coverage()
total_quarters = int(coverage["quarters"].sum())
earliest_date = coverage["first_quarter"].min()
latest_date = coverage["latest_quarter"].max()

# Row 1: Compact live metrics
m1, m2, m3, m4 = st.columns(4, gap="medium")
m1.metric("Companies", str(len(coverage)))
m2.metric("Company quarters", f"{total_quarters:,}")
m3.metric("Earliest quarter", nice_date(earliest_date))
m4.metric("Latest quarter", nice_date(latest_date))

# Row 2: Two side-by-side methodology cards
left, right = st.columns(2, gap="medium")
with left:
    st.markdown(
        """
        <div class="info-card">
            <h2>Where the data comes from</h2>
            <p>
                Official <strong>SEC EDGAR company facts API</strong> (XBRL filings) for Apple,
                Microsoft, Alphabet, Amazon, Meta, and Nvidia. A pandas ETL pipeline loads four
                metrics — revenue, cost of revenue, operating income, and net income — into
                SQLite (<code>finance.db</code>) with SQL views in <code>sql/views.sql</code>.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
with right:
    st.markdown(
        """
        <div class="info-card">
            <h2>How Q4 is derived</h2>
            <p>
                10-Q filings report Q1, Q2, and Q3 separately, while 10-K filings usually report
                the <strong>full fiscal year</strong> instead of standalone Q4. Q4 is derived as:
                <code>Q4 = Full Fiscal Year − (Q1 + Q2 + Q3)</code>, giving a continuous
                quarterly series for trend charts and YoY growth.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with panel("finding"):
    panel_header("What I found in the latest quarter", "Nvidia sells less than Amazon but keeps far more of each sale")
    st.markdown(f"[Read the one-page finding]({GITHUB_URL}/blob/main/docs/latest_quarter_finding.md)")

score, *older = load_scores()
with panel("score"):
    panel_header(
        f"Accuracy test: {score['right']} of {score['answers']} answers right",
        f"{score['questions']} questions, each asked {score['answers'] // score['questions']} times, on {nice_date(score['date'])}",
    )
    lines = [f"- **What it got wrong:** {miss}" for miss in score["misses"]]
    if older:
        earlier = ", ".join(f"{run['right']} of {run['answers']} on {nice_date(run['date'])}" for run in older)
        lines.append(f"- **Earlier runs:** {earlier}. The AI can answer differently each time, so the score moves a little.")
    lines += [
        "- **How the answers were checked:** 10 by hand in SEC filings. 13 come from SQL on this same database, so they "
        "would share any mistake in its data. The other 7 can't be answered from this data, and the right reply is to say so.",
        "- **What it can't tell you:** the questions name companies and dates clearly. Vaguer questions may do worse.",
        "",
        f"[See every question, query and result]({GITHUB_URL}/tree/main/tests/accuracy)",
    ]
    st.markdown("\n".join(lines))

# Row 3: Live DB coverage table + honest limits side-by-side
cov_col, lim_col = st.columns([1.1, 1.3], gap="medium")

with cov_col:
    with panel("coverage"):
        panel_header("What the database holds", "Every quarter with data, counted live")
        display_cov = coverage[["company", "quarters", "first_quarter", "latest_quarter"]].copy()
        display_cov.columns = ["Company", "Quarters", "First", "Latest"]
        for name in ("First", "Latest"):
            display_cov[name] = pd.to_datetime(display_cov[name])
        st.dataframe(
            display_cov,
            hide_index=True,
            width="stretch",
            column_config={
                name: st.column_config.DateColumn(format="MMM D, YYYY") for name in ("First", "Latest")
            },
        )

with lim_col:
    with panel("limits"):
        panel_header("Honest limits", "Keep these in mind when you read the numbers")
        st.markdown(
            """
            - **Different fiscal calendars:** Quarter-end dates don't always match (e.g., Nvidia ends in October vs. September for others).
            - **Uneven history length:** Each company's earliest SEC XBRL filing starts in a different year.
            - **Year-over-year growth:** `sql/views.sql` finds the quarter one year earlier by its date. If the SEC data lacks that quarter, growth is left empty.
            - **XBRL tag differences & rounding:** SEC tags vary over time, and derived Q4 can differ slightly from press releases due to rounding or restatements.
            - **Made-up values:** The AI writes the query, not the answer. A query that only types in a number is refused, but not every invented value can be caught. Check a figure in its SEC filing before you rely on it.
            - **Limited live questions:** On **Ask the agent**, you get 3 live questions per visit and everyone together gets 50 a day, because each one costs money. Reloading the page starts a new visit. The rest are saved answers. The API key is never in the code.
            """
        )

# Row 4: Compact 4-step architecture strip
section_heading("How it is built")
a1, a2, a3, a4 = st.columns(4, gap="medium")
with a1:
    st.markdown(
        '<div class="info-card"><h3>1. ETL (scripts/)</h3>'
        "<p>Fetches SEC JSON, derives Q4, cleans metrics in pandas, loads <code>finance.db</code>.</p></div>",
        unsafe_allow_html=True,
    )
with a2:
    st.markdown(
        '<div class="info-card"><h3>2. SQL Views (sql/)</h3>'
        "<p><code>v_quarterly</code>, <code>v_margins</code>, <code>v_growth</code>, and <code>v_latest_rank</code>.</p></div>",
        unsafe_allow_html=True,
    )
with a3:
    st.markdown(
        '<div class="info-card"><h3>3. Guard (agent/)</h3>'
        "<p><code>sqlglot</code> check: 1 SELECT only, no writes, 200-row cap, <code>?mode=ro</code>.</p></div>",
        unsafe_allow_html=True,
    )
with a4:
    st.markdown(
        '<div class="info-card"><h3>4. UI (dashboard/)</h3>'
        "<p>Multi-page Streamlit + Plotly app reading only from the read-only DB connection.</p></div>",
        unsafe_allow_html=True,
    )

footer()
