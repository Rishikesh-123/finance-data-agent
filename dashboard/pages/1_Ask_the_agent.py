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
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agent.charts import TIME_COLUMNS, choose_chart
from agent.live import MAX_QUESTION_LENGTH, QUESTIONS_PER_VISIT, DailyLimit, answer_live
from dashboard.style import COLORS, footer, hero, panel_header, sidebar_note

st.set_page_config(page_title="Ask the agent", page_icon="💬", layout="wide")

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"
ANSWERS_FILE = DEMO_DIR / "answers.json"

DECLINED_PREFIXES = (
    "If I invested in a company 3 years ago",
    "Update Microsoft's revenue",
)
DECLINED_NOTE = (
    "The AI declined to answer this from the data. Writing is also blocked by a "
    "read-only safety guard as a second line of defence."
)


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


def is_declined_question(question: str) -> bool:
    """Check whether this is one of the questions the agent declined to answer."""
    text = question.strip()
    return any(text.startswith(prefix) for prefix in DECLINED_PREFIXES)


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


def live_chart(df: pd.DataFrame):
    """Draw a live result in the browser, or return None when a chart makes no sense."""
    kind = choose_chart(df)
    if kind == "table":
        return None
    numeric = list(df.select_dtypes("number").columns)
    labels = [c for c in df.columns if c not in numeric and c not in TIME_COLUMNS]
    times = [c for c in df.columns if c in TIME_COLUMNS]
    x = times[0] if kind == "line" else next(iter(labels + times), None)
    if x is None:
        return None
    if kind == "line":
        by_company = "ticker" if "ticker" in df.columns and df["ticker"].nunique() > 1 else None
        fig = px.line(df, x=x, y=numeric[-1], color=by_company, color_discrete_map=COLORS, markers=True)
    else:
        fig = px.bar(df, x=x, y=numeric[-1])
    fig.update_layout(height=360, margin=dict(l=0, r=16, t=14, b=4))
    return fig


def show_live_answer(entry: dict, number: int) -> None:
    """Show one live answer, or say plainly why there is none."""
    with st.container(border=True):
        panel_header("Your question", entry["question"])
        status = entry["status"]
        if status == "ok":
            df = result_table(entry)
            if df.empty:
                st.info("The query ran, but the database has no matching rows.")
            else:
                st.dataframe(df, hide_index=True, width="stretch")
                chart = live_chart(df)
                if chart is not None:
                    st.plotly_chart(chart, width="stretch", key=f"live_chart_{number}")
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
            with st.expander("See the SQL"):
                st.code(entry["sql"], language="sql", wrap_lines=True)


def show_saved_answer(entry: dict) -> None:
    with st.container(border=True):
        panel_header("Question", entry["question"])

        if entry.get("status") == "blocked":
            st.error("Blocked by the safety guard.")
        else:
            st.markdown("**SQL**")
            st.code(entry.get("sql", ""), language="sql")

            st.markdown("**Result**")
            st.dataframe(result_table(entry), hide_index=True, width="stretch")

            chart_name = entry.get("chart")
            if chart_name:
                chart_path = DEMO_DIR / chart_name
                if chart_path.exists():
                    st.markdown("**Chart**")
                    st.image(str(chart_path))

        if is_declined_question(entry["question"]):
            st.info(DECLINED_NOTE)


def live_section(api_key: str) -> None:
    """Let the visitor ask a few questions of their own, then thank them."""
    answers = st.session_state.setdefault("live_answers", [])
    limit = daily_limit()
    message = None

    # The box is drawn after the answer is ready, so the number of questions left is right.
    box = st.container(border=True)
    question = (st.session_state.pop("live_submitted", None) or "").strip()
    if question and len(answers) < QUESTIONS_PER_VISIT:
        if limit.take():
            with box, st.spinner("Writing the SQL and running it..."):
                entry = answer_live(question[:MAX_QUESTION_LENGTH], api_key)
            if entry["status"] == "unavailable":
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
            st.caption("Questions are saved in the app's private log, so please don't type personal information.")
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
    with st.container(border=True):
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
    "Ask a plain-English question -> one read-only SQL SELECT -> safety check -> table and chart.",
    tag="Live" if live_key else "Demo Mode",
)

if live_key:
    live_section(live_key)
saved_section()

# Compact 3-column safety guard explanation
st.markdown('<div class="section-heading">How the Safety Guard Protects finance.db</div>', unsafe_allow_html=True)
c1, c2, c3 = st.columns(3, gap="medium")
with c1:
    st.markdown(
        '<div class="info-card"><h3>1. One Statement Only</h3>'
        "<p>SQL is parsed with <code>sqlglot</code>. Multiple statements and anything "
        "other than <code>SELECT</code> (or <code>WITH ... SELECT</code>) are rejected.</p></div>",
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        '<div class="info-card"><h3>2. No Write Keywords</h3>'
        "<p>Queries containing <code>INSERT</code>, <code>UPDATE</code>, <code>DELETE</code>, "
        "<code>DROP</code>, or <code>CREATE</code> anywhere inside are blocked.</p></div>",
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        '<div class="info-card"><h3>3. Read-Only + Row Cap</h3>'
        "<p>Queries get a 200-row limit, stop after 2 seconds, and run on SQLite opened with "
        "<code>?mode=ro</code>, so the database cannot be modified.</p></div>",
        unsafe_allow_html=True,
    )

footer()
