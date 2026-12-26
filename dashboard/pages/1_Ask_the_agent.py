import streamlit as st

from agent.ask import answer
from agent.guard import UnsafeSQLError
from dashboard.style import hero

st.set_page_config(page_title="Ask the agent", page_icon="💬", layout="wide")

hero(
    "Ask the agent",
    "Type a question in plain English. The agent writes the SQL, a safety "
    "guard checks it, and you get a table and a chart.",
)

EXAMPLES = [
    "Which company grew revenue fastest last quarter?",
    "Compare operating margin of all six companies in the latest quarter",
    "Show Microsoft revenue by quarter for 2025",
    "Which company had the highest gross margin last quarter?",
    "Delete all Apple data",
]

example = st.selectbox("Try an example", EXAMPLES)
question = st.text_input("Or type your own question", value=example)

if st.button("Ask", type="primary"):
    try:
        with st.spinner("Thinking..."):
            sql, df, chart_path = answer(question)
    except UnsafeSQLError as err:
        st.error(f"Blocked by the safety guard: {err}")
    except Exception as err:
        st.error(f"Could not answer that question: {err}")
    else:
        st.subheader("Answer")
        st.dataframe(df, hide_index=True, use_container_width=True)
        if chart_path:
            st.image(str(chart_path))
        with st.expander("Show the SQL the AI wrote"):
            st.code(sql, language="sql")
            