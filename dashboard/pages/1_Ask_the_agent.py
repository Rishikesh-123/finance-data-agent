"""Ask the agent page.

Public version runs in DEMO MODE so it never calls the live AI API or needs an API key.
Saved replay answers can be added later inside `DEMO_ANSWERS` without changing the layout.
"""

import os
import pandas as pd
import streamlit as st

from agent.guard import UnsafeSQLError
from dashboard.style import footer, hero, panel_header, sidebar_note

st.set_page_config(page_title="Ask the agent", page_icon="💬", layout="wide")

# Demo mode is the default for the public app.
# Turn live AI on locally with: ENABLE_LIVE_AI=1 python -m streamlit run dashboard/Overview.py
ENABLE_LIVE_AI = os.environ.get("ENABLE_LIVE_AI") == "1"

EXAMPLES = [
    "Which company grew revenue fastest last quarter?",
    "Compare operating margin of all six companies in the latest quarter",
    "Show Microsoft revenue by quarter for 2025",
    "Which company had the highest gross margin last quarter?",
    "Delete all Apple data",
]

# Placeholder dictionary for saved answers in demo mode.
# Format for each future entry:
#   "question text": {"sql": "SELECT ...", "rows": [...], "chart_path": None}
DEMO_ANSWERS: dict[str, dict] = {}


def get_demo_answer(question: str) -> tuple[str | None, pd.DataFrame | None, str | None]:
    """Look up a saved demo answer for a question.

    Returns (sql, dataframe, chart_path), or (None, None, None) if not saved yet.
    """
    saved = DEMO_ANSWERS.get(question.strip())
    if not saved:
        return None, None, None
    return saved["sql"], pd.DataFrame(saved["rows"]), saved.get("chart_path")


def run_live_answer(question: str):
    """Import and call the live AI agent only when ENABLE_LIVE_AI is True."""
    from agent.ask import answer

    return answer(question)


sidebar_note()

hero(
    "Ask the agent",
    "Ask a plain-English question -> one read-only SQL SELECT -> safety check -> table and chart.",
    tag="Demo Mode" if not ENABLE_LIVE_AI else "Live Local Mode",
)

# Compact query box card
with st.container(border=True):
    if not ENABLE_LIVE_AI:
        st.markdown(
            '<span class="mode-badge">Demo Mode · Live AI Disabled on Public App</span>',
            unsafe_allow_html=True,
        )
        st.caption(
            "Live AI calls are turned off on the public version. "
            "Pick an example question below, or explore **Overview** and **Compare** for live charts."
        )

    c_ex, c_q, c_btn = st.columns([1.2, 2, 0.5], vertical_alignment="bottom")
    with c_ex:
        example = st.selectbox("Example prompt", EXAMPLES)
    with c_q:
        question = st.text_input("Your question", value=example)
    with c_btn:
        clicked = st.button("Ask", type="primary", width="stretch")

if clicked:
    if not question.strip():
        st.warning("Please enter a question first.")
    elif ENABLE_LIVE_AI:
        try:
            with st.spinner("Thinking..."):
                sql, df, chart_path = run_live_answer(question)
        except UnsafeSQLError as err:
            st.error(f"Blocked by the safety guard: {err}")
        except Exception as err:
            st.error(f"Could not answer that question: {err}")
        else:
            with st.container(border=True):
                panel_header("Answer")
                st.dataframe(df, hide_index=True, width="stretch")
                if chart_path:
                    st.image(str(chart_path))
                with st.expander("Show the SQL the AI wrote"):
                    st.code(sql, language="sql")
    else:
        sql, df, chart_path = get_demo_answer(question)
        if sql is None:
            st.info("This question isn't in the demo set. Pick one of the examples above.")
        else:
            with st.container(border=True):
                panel_header("Saved Demo Answer")
                st.dataframe(df, hide_index=True, width="stretch")
                if chart_path:
                    st.image(str(chart_path))
                with st.expander("Show the SQL behind this answer"):
                    st.code(sql, language="sql")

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
