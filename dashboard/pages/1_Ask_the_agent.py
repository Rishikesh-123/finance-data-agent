"""Ask the agent page.

Visitors can ask a few questions of their own, answered live by the AI, when an API key is
set in the app's private settings. After that, or without a key, the page replays the saved
answers in dashboard/demo/answers.json, which costs nothing.
"""

import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import sqlglot
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agent.charts import choose_chart
from agent.live import MAX_QUESTION_LENGTH, QUESTIONS_PER_VISIT, DailyLimit, answer_live
from dashboard.answers import (
    answer_sentence,
    asked_metrics,
    company_column,
    readable_table,
    time_column,
)
from dashboard.filings import filings_for_answer, show_filings
from dashboard.style import NAME_COLORS, data_note, footer, headline, hero, panel, panel_header, section_heading, show_chart, sidebar_note

st.set_page_config(page_title="Ask the agent", page_icon="💬", layout="wide")

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"
ANSWERS_FILE = DEMO_DIR / "answers.json"

@st.cache_data
def load_demo_answers() -> list[dict] | None:
    """Load saved demo answers from dashboard/demo/answers.json.

    Returns None if the file is missing so the page can show a friendly message.
    """
    if not ANSWERS_FILE.exists():
        return None
    return json.loads(ANSWERS_FILE.read_text(encoding="utf-8"))


def find_saved_answer(question: str, answers: list[dict]) -> dict | None:
    """Return the saved entry matching the visitor's question, or None."""
    target = question.strip()
    for item in answers:
        if item.get("question", "").strip() == target:
            return item
    return None


def find_api_key() -> str | None:
    """The key from the app's private settings, or from .env on your own computer."""
    try:
        key = st.secrets.get("ANTHROPIC_API_KEY")
    except StreamlitSecretNotFoundError:
        key = None
    return key or os.environ.get("ANTHROPIC_API_KEY") or None


@st.cache_resource
def daily_limit() -> DailyLimit:
    """One counter shared by every visitor."""
    return DailyLimit()


def result_table(entry: dict) -> pd.DataFrame:
    """The rows as a table. Repeated column names get a number, because a table can't show two the same."""
    names, seen = [], {}
    for name in entry.get("columns", []):
        seen[name] = seen.get(name, 0) + 1
        names.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    return pd.DataFrame(entry.get("rows", []), columns=names)


def answer_chart(df: pd.DataFrame, metric: str):
    """Draw one figure from the answer, or return None when a chart makes no sense."""
    kind = choose_chart(df)
    company, time = company_column(df), time_column(df)
    if kind == "table":
        return None
    x = time if kind == "line" else company or time
    if x is None:
        return None
    # Two rows for the same point would draw a zigzag, or bars stacked into a wrong total.
    several = company is not None and x == time
    if df.duplicated([x, company] if several else [x]).any():
        return None
    # Use the same company names, headings and $ billions as the table.
    data, formats = readable_table(df)
    names = dict(zip(df.columns, data.columns))
    x, y, color = names[x], names[metric], names[company] if company else None
    number = formats.get(y, "%s")
    unit = {"B": " ($ billion)", "M": " ($ million)", "%": " (%)"}.get(number[-1], "")
    options = dict(
        x=x,
        y=y,
        color=color,
        color_discrete_map=NAME_COLORS,
        color_discrete_sequence=["#2563eb"],
        labels={y: y + unit},
        template="plotly_white",
    )
    if kind == "line":
        data[x] = df[time].astype(str)  # the full date again, so the axis is a real timeline
        fig = px.line(data, markers=True, **options)
    else:
        fig = px.bar(data, barmode="group" if several else "relative", **options)
        if len(data) <= 8:
            fig.update_traces(texttemplate="%{y:,.1f}", textposition="outside", textfont_size=12, constraintext="none", cliponaxis=False)
    fig.update_xaxes(title=None)
    fig.update_layout(
        height=360,
        margin=dict(l=0, r=16, t=24, b=4),
        showlegend=several and df[company].nunique() > 1,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
    )
    return fig


def show_charts(df: pd.DataFrame, question: str, key: str) -> None:
    """One chart for each figure the answer sentence talks about, two to a row."""
    metrics = asked_metrics(df, question)
    figs = [fig for fig in (answer_chart(df, metric) for metric in metrics) if fig is not None]
    if len(figs) == 1:
        show_chart(figs[0], key=f"chart_{key}")
        return
    match_scales(figs)
    for start in range(0, len(figs), 2):
        for place, (column, fig) in enumerate(zip(st.columns(2, gap="medium"), figs[start : start + 2])):
            with column:
                show_chart(fig, key=f"chart_{key}_{start + place}")


def match_scales(figs: list) -> None:
    """Give charts in the same unit the same scale, so a small figure doesn't look as big as a large one."""
    units = {}
    for fig in figs:
        title = fig.layout.yaxis.title.text or ""
        units.setdefault(title[title.rfind("(") :] if "(" in title else title, []).append(fig)
    for same_unit in units.values():
        values = [float(v) for fig in same_unit for trace in fig.data for v in trace.y]
        low, high = min(0.0, *values), max(0.0, *values)
        room = (high - low) * 0.1
        for fig in same_unit:
            fig.update_yaxes(range=[low - room if low < 0 else 0, high + room])


def show_table(df: pd.DataFrame) -> None:
    data, formats = readable_table(df)
    config = {name: st.column_config.NumberColumn(format=number) for name, number in formats.items()}
    st.dataframe(data, hide_index=True, width="stretch", column_config=config)


def wrapped_sql(sql: str) -> str:
    """The same SQL over several lines, so it can be read without scrolling sideways."""
    try:
        return sqlglot.parse_one(sql, read="sqlite").sql(dialect="sqlite", pretty=True)
    except sqlglot.errors.SqlglotError:
        return sql


def show_result(entry: dict, key: str) -> None:
    """The answer first, then the picture, then the rows, then how it was found."""
    df = result_table(entry)
    if df.empty:
        st.info("The query ran, but the database has no matching rows.")
        return
    headline(answer_sentence(df, entry["question"]))
    show_charts(df, entry["question"], key)
    if len(df) > 1:
        show_table(df)
    show_sources(entry)


def show_sources(entry: dict) -> None:
    """Links to the filings behind the answer, when its rows say which quarters it used."""
    parts = filings_for_answer(result_table(entry), entry["sql"])
    with st.expander("Check it in the SEC filings"):
        if parts.empty:
            st.markdown(
                "This answer doesn't list the quarters it used, so there is no filing to point at. "
                "The **Compare** page links every quarter to its filing."
            )
        else:
            show_filings(parts)


def show_working(entry: dict) -> None:
    """The exact figures and the SQL, for anyone who wants to check the answer."""
    with st.expander("See how it got this answer"):
        if entry["status"] == "ok" and entry.get("rows"):
            st.markdown("**The exact rows the database returned**")
            st.dataframe(result_table(entry), hide_index=True, width="stretch")
        st.markdown("**The SQL the AI wrote**")
        st.code(wrapped_sql(entry["sql"]), language="sql", wrap_lines=True)


def show_live_answer(entry: dict, number: int) -> None:
    """Show one live answer, or say plainly why there is none."""
    with panel(f"live_{number}"):
        panel_header("Your question", entry["question"])
        status = entry["status"]
        if status == "ok":
            show_result(entry, key=f"live_{number}")
            st.caption("The AI wrote this query just now, and it can be wrong. Check a number before you use it.")
        elif status == "no_answer":
            st.info(
                "This database can't answer that. It has quarterly revenue, cost of revenue, operating income "
                "and net income for Apple, Microsoft, Alphabet, Amazon, Meta and Nvidia."
            )
        elif status == "blocked":
            st.warning("The safety guard stopped this query, so it never ran.")
        else:
            st.warning("The AI's query didn't work or took too long. Try asking in a simpler way.")
        if entry["sql"] and status != "no_answer":
            show_working(entry)


def show_saved_answer(entry: dict) -> None:
    with panel("saved_answer"):
        panel_header("Question", entry["question"])
        if entry.get("status") == "blocked":
            st.error("Blocked by the safety guard.")
        elif entry.get("declined"):
            st.info(entry["declined"])
        else:
            show_result(entry, key="saved")
        if entry.get("sql"):
            show_working(entry)


def live_section(api_key: str) -> None:
    """Let the visitor ask a few questions of their own, then thank them."""
    answers = st.session_state.setdefault("live_answers", [])
    limit = daily_limit()
    message = None

    # The box is drawn after the answer is ready, so the number of questions left is right.
    box = panel("ask")
    question = (st.session_state.pop("live_submitted", None) or "").strip()
    if question and len(answers) < QUESTIONS_PER_VISIT:
        if limit.take():
            with box, st.spinner("Looking it up..."):
                entry = answer_live(question[:MAX_QUESTION_LENGTH], api_key)
            if entry["status"] == "unavailable":
                limit.give_back()
                message = "The AI can't be reached right now. This didn't use up a question. Please try again later."
            else:
                answers.append(entry)

    left = QUESTIONS_PER_VISIT - len(answers)
    with box:
        if left == 0:
            st.success(
                f"Your {QUESTIONS_PER_VISIT} live questions are used up. Thanks for checking out this app! "
                "You can still explore the saved questions below."
            )
        elif limit.reached():
            st.info(
                "Today's live questions are used up, because each one costs a little money. "
                "Please come back tomorrow, or explore the saved questions below."
            )
        else:
            st.markdown(
                f'<span class="mode-badge">Live: {left} of {QUESTIONS_PER_VISIT} questions left</span>',
                unsafe_allow_html=True,
            )
            with st.form("live_form", clear_on_submit=True, border=False):
                c_q, c_btn = st.columns([5, 1], vertical_alignment="bottom")
                with c_q:
                    st.text_input(
                        "Ask your own question",
                        key="live_question",
                        max_chars=MAX_QUESTION_LENGTH,
                        placeholder="Which company had the highest net income in 2025?",
                    )
                with c_btn:
                    st.form_submit_button("Ask", type="primary", width="stretch", on_click=submit_question)
            st.caption(f"Up to {MAX_QUESTION_LENGTH} characters. Questions are saved in the app's private log, so please don't type personal information.")
        if message:
            st.warning(message)

    for number, entry in reversed(list(enumerate(answers, start=1))):
        show_live_answer(entry, number)


def submit_question() -> None:
    st.session_state["live_submitted"] = st.session_state["live_question"]


def saved_section() -> None:
    """Replay the answers the agent gave earlier. This never calls the AI."""
    demo_answers = load_demo_answers()
    if not demo_answers:
        st.info("Saved demo answers aren't available right now. Please check back later.")
        return
    with panel("saved"):
        st.markdown('<span class="mode-badge">Saved answers from the agent. Not live.</span>', unsafe_allow_html=True)
        c_q, c_btn = st.columns([5, 1], vertical_alignment="bottom")
        with c_q:
            selected = st.selectbox("Saved questions", [item["question"] for item in demo_answers])
        with c_btn:
            clicked = st.button("Show", width="stretch")
    if clicked:
        show_saved_answer(find_saved_answer(selected, demo_answers))


sidebar_note()

live_key = find_api_key()

hero(
    "Ask the agent",
    "Ask in plain English. The AI looks it up in the database and gives you the answer, with a chart when it helps.",
    tag="Live" if live_key else "Saved answers",
)

data_note(
    "The database holds only 4 figures for each company and quarter: revenue, cost of revenue, operating income "
    "and net income. Margins and growth are worked out from these. Anything else, such as share prices, isn't there."
)

if live_key:
    live_section(live_key)
saved_section()

# Compact 3-column safety guard explanation
section_heading("How the safety guard protects the data")
c1, c2, c3 = st.columns(3, gap="medium")
with c1:
    st.markdown(
        '<div class="info-card"><h3>1. One question to the database at a time</h3>'
        "<p>SQL is parsed with <code>sqlglot</code>. Multiple statements and anything "
        "other than <code>SELECT</code> (or <code>WITH ... SELECT</code>) are rejected.</p></div>",
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        '<div class="info-card"><h3>2. Looking only, no changing</h3>'
        "<p>Queries containing <code>INSERT</code>, <code>UPDATE</code>, <code>DELETE</code>, "
        "<code>DROP</code>, or <code>CREATE</code> anywhere inside are blocked.</p></div>",
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        '<div class="info-card"><h3>3. Read-only, with limits</h3>'
        "<p>Queries get a 200-row limit, stop after 2 seconds, and run on SQLite opened with "
        "<code>?mode=ro</code>, so the database cannot be modified.</p></div>",
        unsafe_allow_html=True,
    )

footer()
