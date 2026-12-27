"""Ask the agent page.

Replays saved answers from dashboard/demo/answers.json so the public dashboard
never calls the AI API live or needs an API key.
"""

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

import sys
from pathlib import Path as _Path

# Make the project root importable when Streamlit runs this file directly (e.g. on Streamlit Cloud).
sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

from dashboard.style import footer, hero, panel_header, sidebar_note

st.set_page_config(page_title="Ask the agent", page_icon="💬", layout="wide")

# Demo mode is the default for the public app.
# Do not add or call live AI code here when ENABLE_LIVE_AI is False.
ENABLE_LIVE_AI = os.environ.get("ENABLE_LIVE_AI") == "1"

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


sidebar_note()

hero(
    "Ask the agent",
    "Ask a plain-English question -> one read-only SQL SELECT -> safety check -> table and chart.",
    tag="Demo Mode" if not ENABLE_LIVE_AI else "Live Mode",
)

demo_answers = load_demo_answers()

if demo_answers is None:
    st.info("Saved demo answers aren't available right now. Please check back later.")
    footer()
    st.stop()

if not demo_answers:
    st.info("There are no saved demo questions yet.")
    footer()
    st.stop()

saved_questions = [item["question"] for item in demo_answers]

# Compact query box card
with st.container(border=True):
    st.markdown(
        '<span class="mode-badge">Demo mode: saved answers from the agent. Not live.</span>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Pick one of the saved questions below to inspect the SQL, table, and chart produced by the agent."
    )

    c_ex, c_q, c_btn = st.columns([1.4, 1.8, 0.5], vertical_alignment="bottom")
    with c_ex:
        selected_question = st.selectbox("Saved questions", saved_questions)
    with c_q:
        question = st.text_input("Selected question", value=selected_question)
    with c_btn:
        clicked = st.button("Ask", type="primary", width="stretch")

if clicked:
    entry = find_saved_answer(question, demo_answers)

    if entry is None:
        st.info(
            "This public demo replays saved answers. "
            "Pick one of the questions above to see the agent at work."
        )
    else:
        with st.container(border=True):
            panel_header("Question", entry["question"])

            if entry.get("status") == "blocked":
                st.error("Blocked by the safety guard.")
            else:
                st.markdown("**SQL**")
                st.code(entry.get("sql", ""), language="sql")

                st.markdown("**Result**")
                df = pd.DataFrame(entry.get("rows", []), columns=entry.get("columns", []))
                st.dataframe(df, hide_index=True, width="stretch")

                chart_name = entry.get("chart")
                if chart_name:
                    chart_path = DEMO_DIR / chart_name
                    if chart_path.exists():
                        st.markdown("**Chart**")
                        st.image(str(chart_path))

            if is_declined_question(entry["question"]):
                st.info(DECLINED_NOTE)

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
        "<p>Queries get a 200-row limit and execute on SQLite opened with "
        "<code>?mode=ro</code>, so the database cannot be modified.</p></div>",
        unsafe_allow_html=True,
    )

footer()
