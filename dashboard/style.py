import streamlit as st

NAMES = {
    "AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Alphabet",
    "AMZN": "Amazon", "META": "Meta", "NVDA": "Nvidia",
}
COLORS = {
    "AAPL": "#64748b", "MSFT": "#2563eb", "GOOGL": "#f59e0b",
    "AMZN": "#f97316", "META": "#7c3aed", "NVDA": "#16a34a",
}

CSS_RULES = """
.block-container { padding-top: 1.5rem; max-width: 1200px; }
.hero {
    background: linear-gradient(120deg, #0f172a 0%, #1e3a8a 55%, #2563eb 100%);
    padding: 2rem 2.2rem; border-radius: 18px; margin-bottom: 1.5rem;
}
.hero h1 { color: #ffffff; margin: 0 0 .4rem 0; font-size: 2.2rem; }
.hero p { color: #cbd5e1; margin: 0; font-size: 1.05rem; }
[data-testid="stMetric"] {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px;
    padding: 14px 16px; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}
"""


def wrap(tag: str, inner: str) -> str:
    """Put text inside an HTML tag, e.g. wrap("p", "hi") gives a paragraph."""
    return f"<{tag}>{inner}</{tag}>"


def hero(title: str, subtitle: str) -> None:
    """Inject the shared CSS and draw the banner at the top of a page."""
    st.markdown(wrap("style", CSS_RULES), unsafe_allow_html=True)
    banner = wrap("h1", title) + wrap("p", subtitle)
    st.markdown(
        f'<div class="hero">{banner}</div>',
        unsafe_allow_html=True,
    )