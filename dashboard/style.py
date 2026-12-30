"""Shared company colours, names, CSS, and reusable SaaS-style layout helpers."""

import html
from datetime import date

import streamlit as st

GITHUB_URL = "https://github.com/Rishikesh-123/finance-data-agent"

# One readable display name per stock ticker.
NAMES = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "GOOGL": "Alphabet",
    "AMZN": "Amazon",
    "META": "Meta",
    "NVDA": "Nvidia",
}

# One consistent colour per company, used on every chart and card. Picked so that any two still
# look different to people with the common kinds of colour blindness.
COLORS = {
    "AAPL": "#1e293b",   # near black
    "MSFT": "#2563eb",   # blue
    "GOOGL": "#ec4899",  # pink
    "AMZN": "#c2790a",   # amber
    "META": "#86198f",   # purple
    "NVDA": "#166534",   # green
}
NAME_COLORS = {NAMES[ticker]: color for ticker, color in COLORS.items()}

# Balanced SaaS analytics CSS: crisp cards, clean 1rem rhythm, no dead top gap, not cramped.
CSS_RULES = """
/* Hide default Streamlit menu, Deploy button, status widget, and footer */
#MainMenu { visibility: hidden; }
[data-testid="stDeployButton"] { display: none; }
[data-testid="stStatusWidget"] { display: none; }
header[data-testid="stHeader"] {
    background: transparent;
    height: 2.25rem;
}
footer { visibility: hidden; }

/* Balanced page width and comfortable outer padding */
.block-container {
    padding-top: 1.25rem;
    padding-bottom: 2.25rem;
    padding-left: 2rem;
    padding-right: 2rem;
    max-width: 1280px;
}

/* Consistent, breathable spacing between stacked elements */
[data-testid="stVerticalBlock"] {
    gap: 1rem;
}

/* Streamlit pulls the next element up over custom HTML. Undo that, so nothing touches. */
[data-testid="stMarkdownContainer"]:has(> .hero, > .data-note, > .headline, > .kpi-strip, > .info-card, .section-heading) {
    margin-bottom: 0;
}

section[data-testid="stSidebar"] > div {
    padding-top: 1.5rem;
}

/* Clean SaaS header bar: strong hierarchy without eating half the screen */
.hero {
    background: linear-gradient(120deg, #0f172a 0%, #1e3a8a 65%, #2563eb 100%);
    padding: 1.35rem 1.75rem;
    border-radius: 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    flex-wrap: wrap;
    box-shadow: 0 6px 20px rgba(15, 23, 42, 0.08);
}
.hero-left { min-width: 240px; }
.hero h1 {
    color: #ffffff;
    margin: 0;
    font-size: 1.55rem;
    line-height: 1.25;
    font-weight: 700;
    letter-spacing: -0.015em;
}
.hero p {
    color: #dbeafe;
    margin: 0.3rem 0 0 0;
    font-size: 0.92rem;
    line-height: 1.45;
}
.hero-pill {
    display: inline-block;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.25);
    color: #eff6ff;
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 5px 12px;
    border-radius: 999px;
    white-space: nowrap;
}

/* "Data as of" line under the header bar */
.data-note {
    color: #475569;
    font-size: 0.85rem;
}

/* The headline sentence on Overview, and the answer sentence on Ask the agent */
.headline {
    color: #0f172a;
    font-size: 1.15rem;
    font-weight: 600;
    line-height: 1.5;
    margin: 0 !important;
}

/* Company cards: one grid whose column count follows the space it really has
   (the sidebar takes some), so a value like $201.9B never has to split. */
.kpi-strip {
    container-type: inline-size;
}
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
}
@container (max-width: 640px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .kpi-card { padding: 12px; }
}
.kpi-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-top: 3px solid var(--accent, #2563eb);
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
}
.kpi-company {
    font-size: 0.86rem;
    font-weight: 600;
    color: #334155;
}
.kpi-ticker {
    font-size: 0.7rem;
    color: #475569;
    background: #f1f5f9;
    padding: 2px 6px;
    border-radius: 5px;
    font-weight: 600;
}
.kpi-value {
    font-size: 1.38rem;
    font-weight: 700;
    color: #0f172a;
    line-height: 1.25;
    white-space: nowrap;
}
.kpi-value small { font-size: 0.74rem; font-weight: 500; color: #475569; }
.kpi-delta {
    display: inline-block;
    font-size: 0.74rem;
    font-weight: 600;
    margin-top: 8px;
    padding: 2px 8px;
    border-radius: 999px;
    background: #ecfdf5;
    color: #15803d;
}
.kpi-delta.neg {
    background: #fef2f2;
    color: #b91c1c;
}
.kpi-line {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-size: 0.8rem;
    color: #475569;
    margin-top: 6px;
}
.kpi-delta + .kpi-line { margin-top: 10px; }
.kpi-source {
    font-size: 0.76rem;
    color: #475569;
    margin-top: 10px;
    padding-top: 8px;
    border-top: 1px solid #e2e8f0;
}
.kpi-source a { color: #1d4ed8; }
.kpi-line strong { color: #0f172a; }

/* Two charts side by side need room for their labels, so on a narrow page they go under each other */
.st-key-chart_pair { container-type: inline-size; }
@container (max-width: 660px) {
    .st-key-chart_pair [data-testid="stColumn"] { min-width: 100%; }
}

/* Streamlit's "Press Enter to submit" hint sits on top of long text in the box. The Ask button is next to it. */
[data-testid="InputInstructions"] { display: none; }

/* White bordered panel look for chart containers and tables */
[class*="st-key-panel_"] {
    background: #ffffff;
    border: 1px solid #e2e8f0 !important;
    border-radius: 14px !important;
    padding: 1.05rem 1.25rem !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}

/* Keep default Streamlit metric cards consistent */
[data-testid="stMetric"] {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}

/* Streamlit's own small text and links are too pale to read easily */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color: #475569;
    opacity: 1;
}
[data-testid="stCaptionContainer"] a { color: #1d4ed8 !important; }
[data-testid="stButtonGroup"] button[aria-pressed="true"] p { color: #1d4ed8 !important; }

[data-testid="stMetricValue"] { font-size: 1.4rem; font-weight: 700; }

/* Section and panel titles */
.section-heading, .panel-title { padding: 0 !important; }
.section-heading {
    font-size: 0.8rem !important;
    font-weight: 700 !important;
    color: #475569;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin: 0.4rem 0 0 0 !important;
}
.panel-title {
    font-size: 0.98rem !important;
    font-weight: 700 !important;
    color: #0f172a;
    margin: 0 !important;
}
.panel-sub {
    font-size: 0.8rem;
    color: #475569;
    margin: 2px 0 10px 0;
}

/* Info cards used on Ask and About pages */
.info-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 16px 18px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    height: 100%;
}
.info-card h2, .info-card h3 {
    margin: 0 0 0.45rem 0;
    padding: 0;
    font-size: 0.96rem;
    font-weight: 700;
    color: #0f172a;
}
.info-card p {
    margin: 0;
    font-size: 0.88rem;
    color: #475569;
    line-height: 1.5;
}

/* Clean pill badge */
.mode-badge {
    display: inline-block;
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    padding: 3px 10px;
}

/* Shared page footer */
.app-footer {
    margin-top: 1.75rem;
    padding-top: 0.9rem;
    border-top: 1px solid #e2e8f0;
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 0.8rem;
    color: #475569;
}
.app-footer a {
    color: #2563eb;
    text-decoration: none;
    font-weight: 600;
}
.app-footer a:hover {
    text-decoration: underline;
}
"""


def inject_css() -> None:
    """Apply the shared stylesheet once on a page."""
    st.markdown(f"<style>{CSS_RULES}</style>", unsafe_allow_html=True)


def hero(title: str, subtitle: str, tag: str = "SEC Filings Analytics") -> None:
    """Inject shared CSS and draw a clean SaaS header bar."""
    inject_css()
    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-left">
                <h1>{html.escape(title)}</h1>
                <p>{html.escape(subtitle)}</p>
            </div>
            <span class="hero-pill">{html.escape(tag)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def nice_date(iso: str) -> str:
    """2026-09-30 becomes Sep 30, 2026."""
    day = date.fromisoformat(iso)
    return f"{day:%b} {day.day}, {day.year}"


def data_note(text: str) -> None:
    """A small line under the header bar, such as how fresh the data is."""
    st.markdown(f'<div class="data-note">{html.escape(text)}</div>', unsafe_allow_html=True)


def headline(text: str) -> None:
    """One plain sentence that says what the page or the answer shows."""
    text = " ".join(text.split())  # a blank line would end the HTML block early
    st.markdown(f'<p class="headline">{html.escape(text)}</p>', unsafe_allow_html=True)


def panel(name: str):
    """A white card. The name must be different for every card on a page: the CSS finds cards by it."""
    return st.container(border=True, key=f"panel_{name}")


def show_chart(fig, key: str) -> None:
    """Draw a chart the same way everywhere: readable text, no toolbar over the data, no zoom by accident."""
    ink, grid = "#475569", "#e2e8f0"
    fig.update_layout(
        font_color=ink,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        dragmode=False,
        legend_font_color=ink,
    )
    axis = dict(fixedrange=True, gridcolor=grid, zerolinecolor="#94a3b8", tickfont_color=ink, title_font_color=ink)
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})


def panel_header(title: str, subtitle: str = "") -> None:
    """Title/subtitle header inside a white dashboard card."""
    sub_html = f'<div class="panel-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<h2 class="panel-title">{html.escape(title)}</h2>{sub_html}', unsafe_allow_html=True)


def section_heading(text: str) -> None:
    st.markdown(f'<h2 class="section-heading">{html.escape(text)}</h2>', unsafe_allow_html=True)


def filing_links(filings: list[tuple[str, str]]) -> str:
    links = ", ".join(
        f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{html.escape(form)}</a>' for form, url in filings
    )
    return f'<div class="kpi-source">SEC filing{"s" if len(filings) > 1 else ""}: {links}</div>'


def kpi_strip(items: list[dict]) -> None:
    """Render the company cards in one grid, each with its company's colour accent.

    Each item needs: company, ticker, value, delta_text, is_positive, lines (pairs of label and figure),
    filings (pairs of form name and link).
    """
    cards = []
    for item in items:
        delta_class = "kpi-delta" if item["is_positive"] else "kpi-delta neg"
        lines = "".join(
            f'<div class="kpi-line"><span>{html.escape(name)}</span><strong>{html.escape(figure)}</strong></div>'
            for name, figure in item["lines"]
        )
        cards.append(
            f'<div class="kpi-card" style="--accent:{COLORS.get(item["ticker"], "#2563eb")}">'
            f'<div class="kpi-top">'
            f'<span class="kpi-company">{html.escape(item["company"])}</span>'
            f'<span class="kpi-ticker">{html.escape(item["ticker"])}</span>'
            f"</div>"
            f'<div class="kpi-value">{html.escape(item["value"])} <small>revenue</small></div>'
            f'<span class="{delta_class}">{html.escape(item["delta_text"])}</span>'
            f"{lines}{filing_links(item['filings'])}</div>"
        )
    st.markdown(
        f'<div class="kpi-strip"><div class="kpi-grid">{"".join(cards)}</div></div>',
        unsafe_allow_html=True,
    )


def sidebar_note() -> None:
    """Keep the sidebar informative and consistent across all pages."""
    with st.sidebar:
        st.markdown("### Finance Data Agent")
        st.caption(
            "Quarterly results of Apple, Microsoft, Alphabet, Amazon, Meta and Nvidia, "
            "from their official filings."
        )
        st.divider()
        st.caption(f"[Source code on GitHub]({GITHUB_URL})")


def footer() -> None:
    """Render the shared footer with a link to the GitHub repository."""
    st.markdown(
        f"""
        <div class="app-footer">
            <span>Data: company filings to the SEC, the US stock market regulator</span>
            <span>Code: <a href="{GITHUB_URL}" target="_blank">github.com/Rishikesh-123/finance-data-agent</a></span>
        </div>
        """,
        unsafe_allow_html=True,
    )
