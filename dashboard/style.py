"""Shared company colours, names, CSS, and reusable SaaS-style layout helpers."""

import html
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

# One consistent colour per company, used on every chart and card.
COLORS = {
    "AAPL": "#475569",   # slate
    "MSFT": "#2563eb",   # blue
    "GOOGL": "#d97706",  # amber
    "AMZN": "#ea580c",   # orange
    "META": "#7c3aed",   # purple
    "NVDA": "#16a34a",   # green
}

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
    margin-top: 1rem;
}

/* Key-takeaways strip: 4 clean, airy cards */
.takeaways {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-top: 1.25rem;
    margin-bottom: 1.25rem;
}
@media (max-width: 960px) {
    .takeaways { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.takeaway-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-left: 3px solid var(--accent, #2563eb);
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.takeaway-label {
    color: #64748b;
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
.takeaway-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
    margin-top: 6px;
}
.takeaway-value {
    color: #0f172a;
    font-size: 1.05rem;
    font-weight: 700;
}
.takeaway-metric {
    color: var(--accent, #2563eb);
    font-size: 0.92rem;
    font-weight: 700;
}
.takeaway-detail {
    color: #64748b;
    font-size: 0.78rem;
    margin-top: 4px;
}

/* Company KPI cards: one grid whose column count follows the space it really has
   (the sidebar takes some), so a value like $201.9B never has to split. */
.kpi-strip {
    container-type: inline-size;
    margin-bottom: 1.5rem;
}
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 14px;
}
@container (max-width: 1000px) {
    .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@container (max-width: 480px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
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
    color: #64748b;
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
.kpi-date {
    font-size: 0.72rem;
    color: #94a3b8;
    margin-top: 6px;
}

/* White bordered panel look for chart containers and tables */
div[data-testid="stVerticalBlockBorderWrapper"] {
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

/* Section and panel titles */
.section-heading {
    font-size: 0.8rem;
    font-weight: 700;
    color: #475569;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin: 0.4rem 0 0 0;
}
.panel-title {
    font-size: 0.98rem;
    font-weight: 700;
    color: #0f172a;
    margin: 0;
}
.panel-sub {
    font-size: 0.8rem;
    color: #64748b;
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
.info-card h3 {
    margin: 0 0 0.45rem 0;
    font-size: 0.96rem;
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
    color: #64748b;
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


def data_note(as_of: str, first_end: str, last_end: str) -> None:
    """Say how fresh the data is, right under the header bar."""
    st.markdown(
        f'<div class="data-note"><strong>Data as of {html.escape(as_of)}</strong>, the newest SEC filing loaded. '
        f"Latest quarters ended between {html.escape(first_end)} and {html.escape(last_end)}, "
        "because fiscal calendars differ.</div>",
        unsafe_allow_html=True,
    )


def panel_header(title: str, subtitle: str = "") -> None:
    """Title/subtitle header inside a white dashboard card."""
    sub_html = f'<div class="panel-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<div class="panel-title">{html.escape(title)}</div>{sub_html}', unsafe_allow_html=True)


def takeaways_strip(items: list[dict]) -> None:
    """Render a 4-card key-takeaways strip computed from real data.

    Each item needs: label, value, metric, detail, color.
    """
    cards = []
    for item in items:
        color = item.get("color", "#2563eb")
        cards.append(
            f'<div class="takeaway-card" style="--accent:{color}">'
            f'<div class="takeaway-label">{html.escape(str(item["label"]))}</div>'
            f'<div class="takeaway-row">'
            f'<span class="takeaway-value">{html.escape(str(item["value"]))}</span>'
            f'<span class="takeaway-metric">{html.escape(str(item["metric"]))}</span>'
            f"</div>"
            f'<div class="takeaway-detail">{html.escape(str(item["detail"]))}</div>'
            f"</div>"
        )
    st.markdown(f'<div class="takeaways">{"".join(cards)}</div>', unsafe_allow_html=True)


def kpi_strip(items: list[dict]) -> None:
    """Render the company KPI cards in one grid, each with its company's colour accent.

    Each item needs: company, ticker, value, delta_text, is_positive, period_end.
    """
    cards = []
    for item in items:
        color = COLORS.get(item["ticker"], "#2563eb")
        delta_class = "kpi-delta" if item["is_positive"] else "kpi-delta neg"
        cards.append(
            f'<div class="kpi-card" style="--accent:{color}">'
            f'<div class="kpi-top">'
            f'<span class="kpi-company">{html.escape(item["company"])}</span>'
            f'<span class="kpi-ticker">{html.escape(item["ticker"])}</span>'
            f"</div>"
            f'<div class="kpi-value">{html.escape(item["value"])}</div>'
            f'<span class="{delta_class}">{html.escape(item["delta_text"])}</span>'
            f'<div class="kpi-date">Ended {html.escape(item["period_end"])}</div>'
            f"</div>"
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
            "Quarterly SEC filing analytics for Apple, Microsoft, Alphabet, "
            "Amazon, Meta, and Nvidia."
        )
        st.divider()
        st.caption(f"Source code: [GitHub Repo]({GITHUB_URL})")


def footer() -> None:
    """Render the shared footer with a link to the GitHub repository."""
    st.markdown(
        f"""
        <div class="app-footer">
            <span>Data source: SEC EDGAR company facts · Read-only SQLite analytics</span>
            <span>Source: <a href="{GITHUB_URL}" target="_blank">github.com/Rishikesh-123/finance-data-agent</a></span>
        </div>
        """,
        unsafe_allow_html=True,
    )
