"""Check the plain sentences, the readable numbers and the colours on the dashboard. No model is called."""
import html
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard.answers import answer_sentence, asked_metrics, kind_of, label, main_metric, money, readable_table  # noqa: E402
from dashboard.style import CSS_RULES  # noqa: E402

DEMO = json.loads((ROOT / "dashboard" / "demo" / "answers.json").read_text(encoding="utf-8"))
QUESTIONS = {
    q["id"]: q["question"]
    for q in json.loads((ROOT / "tests" / "accuracy" / "questions.json").read_text(encoding="utf-8"))
}
RUNS = sorted((ROOT / "tests" / "accuracy" / "results").glob("run-*.json"))
ASK_PAGE = str(ROOT / "dashboard" / "pages" / "1_Ask_the_agent.py")


@pytest.mark.parametrize(
    "value, text",
    [
        (114477000000, "$114.5 billion"),
        (999960000, "$1.0 billion"),
        (4300000, "$4.3 million"),
        (-2709000000, "-$2.7 billion"),
        (1.4, "1.4"),
    ],
)
def test_money(value, text):
    assert money(value) == text


@pytest.mark.parametrize(
    "column, kind",
    [
        ("net_income_usd", "money"),
        ("revenue_prior_period", "money"),
        ("yoy_growth_pct", "percent"),
        ("change_pct_points", "points"),
        ("companies_growing_over_20_pct", "count"),  # a number of companies, not a percentage
        ("op_margin_rank", "count"),
        ("year_ago_period_end", "time"),
        ("amazon_share", "other"),
    ],
)
def test_kind_of_column(column, kind):
    assert kind_of(column) == kind


def test_labels():
    assert label("total_net_income_usd") == "Total net income"
    assert label("companies_growing_over_20_pct") == "Companies growing over 20%"
    assert label("gross_margin_pct_2025_09_30") == "Gross margin (Sep 30, 2025)"
    assert label("year_ago_operating_income") == "Operating income a year ago"
    assert label("ticker") == "Company"
    assert label("amazon_revenue") == "Amazon revenue"


@pytest.mark.parametrize(
    "columns, rows, sentence",
    [
        (
            ["ticker", "period_end", "revenue"],
            [["AAPL", "2026-09-26", 114477000000]],
            "Apple's revenue was $114.5 billion in the quarter that ended Sep 26, 2026.",
        ),
        (["companies_growing_over_20_pct"], [[3]], "Companies growing over 20%: 3."),
        (["total_revenue"], [[None]], "The database has no figure for this."),
        (
            ["ticker", "yoy_growth_pct"],
            [["META", 26.1], ["NVDA", 103.2], ["AAPL", 11.7]],
            "Of these 3 companies, Nvidia has the highest year-over-year growth, 103.2%. Apple has the lowest, 11.7%.",
        ),
        (  # newest first still reads oldest to newest
            ["ticker", "period_end", "net_income"],
            [["META", "2026-09-30", 3000000000], ["META", "2025-09-30", 2709000000]],
            "Meta's net income went from $2.7 billion (Sep 30, 2025) to $3.0 billion (Sep 30, 2026).",
        ),
        (  # a tie has no single winner, so the sentence claims none
            ["ticker", "revenue"],
            [["META", 5000000000], ["NVDA", 5000000000]],
            "The answer has 2 rows. They are in the table below.",
        ),
    ],
)
def test_sentence(columns, rows, sentence):
    assert answer_sentence(pd.DataFrame(rows, columns=columns)) == sentence


REVENUE_AND_GROWTH = pd.DataFrame(
    [
        ["NVDA", "2026-07-26", 96000000000, 105.9],
        ["MSFT", "2026-06-30", 90000000000, 17.7],
        ["NVDA", "2026-10-25", 115844000000, 103.2],
        ["MSFT", "2026-09-30", 92300000000, 18.8],
    ],
    columns=["ticker", "period_end", "revenue", "yoy_growth_pct"],
)


@pytest.mark.parametrize(
    "question, metric",
    [
        ("How did Nvidia's and Microsoft's revenue change over the last year?", "revenue"),
        ("Compare Nvidia and Microsoft revenue by quarter", "revenue"),
        ("How fast did Nvidia and Microsoft grow each quarter?", "yoy_growth_pct"),
        ("Show the growth in revenue for Nvidia and Microsoft", "yoy_growth_pct"),
        ("Show revenue growth for Nvidia and Microsoft", "yoy_growth_pct"),
        ("Nvidia and Microsoft, please", "yoy_growth_pct"),  # names no figure, so the last one
    ],
)
def test_the_figure_shown_is_the_one_asked_about(question, metric):
    df = REVENUE_AND_GROWTH
    if question.startswith("Show revenue growth"):
        df = df.rename(columns={"yoy_growth_pct": "yoy_revenue_growth_pct"})
        metric = "yoy_revenue_growth_pct"
    assert main_metric(df, question) == metric
    assert main_metric(df[["ticker", "period_end", df.columns[3], "revenue"]], question) == (
        "revenue" if "please" in question else metric
    )


def test_two_companies_over_time_get_a_sentence_each():
    text = answer_sentence(REVENUE_AND_GROWTH, "How did Nvidia's and Microsoft's revenue change?")
    assert text == (
        "Nvidia's revenue went from $96.0 billion (Jul 26, 2026) to $115.8 billion (Oct 25, 2026). "
        "Microsoft's revenue went from $90.0 billion (Jun 30, 2026) to $92.3 billion (Sep 30, 2026)."
    )


TWO_COMPANIES = pd.DataFrame(
    [["AMZN", "2026-09-30", 201944000000, 28076000000], ["NVDA", "2026-10-25", 115844000000, 77520000000]],
    columns=["ticker", "period_end", "revenue", "operating_income"],
)


@pytest.mark.parametrize(
    "question, columns, figures",
    [
        ("Compare Amazon and Nvidia's revenue and operating income", ["revenue", "operating_income"], None),
        ("Compare sales and operating profit", ["revenue", "operating_income"], None),
        ("Compare revenue and profit", ["revenue", "operating_income", "net_income"], ["revenue", "net_income"]),
        ("Compare operating income", ["revenue", "operating_income"], ["operating_income"]),
        ("Compare cost of revenue", ["revenue", "cost_of_revenue"], ["cost_of_revenue"]),
        ("Compare revenue growth", ["revenue", "yoy_growth_pct"], ["yoy_growth_pct"]),
        ("Compare revenue and growth", ["revenue", "yoy_growth_pct"], None),
        ("Compare gross and operating margins", ["gross_margin_pct", "operating_margin_pct"], None),
        ("Compare them", ["revenue", "operating_income"], ["operating_income"]),  # names none, so the last one
    ],
)
def test_every_figure_the_question_names_is_covered(question, columns, figures):
    df = pd.DataFrame([["AMZN", *range(1, len(columns) + 1)], ["NVDA", *range(11, len(columns) + 11)]], columns=["ticker", *columns])
    assert asked_metrics(df, question) == (figures or columns)


def test_sentence_covers_two_figures():
    question = "Compare Amazon and Nvidia's revenue and operating income"
    assert answer_sentence(TWO_COMPANIES, question) == (
        "Amazon has the higher revenue, $201.9 billion against Nvidia's $115.8 billion. "
        "Nvidia has the higher operating income, $77.5 billion against Amazon's $28.1 billion."
    )
    year_ago = TWO_COMPANIES.assign(period_end=["2025-09-30", "2025-10-26"], revenue=[180169000000, 57006000000])
    assert answer_sentence(pd.concat([year_ago, TWO_COMPANIES]), question).startswith(
        "Between Sep 30, 2025 and Sep 30, 2026, Amazon's revenue went from $180.2 billion to $201.9 billion "
        "and operating income went from "
    )


def exam_results():
    for path in RUNS:
        for result in json.loads(path.read_text(encoding="utf-8"))["results"]:
            if result.get("rows"):
                yield result


def test_every_exam_answer_gets_a_sentence_with_only_its_own_numbers():
    """Each dollar figure in a sentence must be a rounded figure from the rows, never anything else."""
    checked = 0
    for result in exam_results():
        df = pd.DataFrame(result["rows"], columns=result["columns"])
        text = answer_sentence(df, QUESTIONS[result["id"]])
        assert text.endswith("."), result["id"]
        figures = [v for v in df.select_dtypes("number").to_numpy().ravel() if pd.notna(v)]
        for found in re.findall(r"-?\$[\d.,]+ (?:trillion|billion|million)", text):
            assert found in {money(v) for v in figures}, (result["id"], text)
            checked += 1
        for found in re.findall(r"(-?[\d.,]+)%[,.)]", text.replace("20%", "")):
            # A text cell can hold percentages too, such as "NVDA (103.2%)".
            in_text = [str(cell) for row in result["rows"] for cell in row if isinstance(cell, str)]
            assert found in {f"{v:,.1f}" for v in figures} or any(f"{found}%" in cell for cell in in_text), (result["id"], text)
            checked += 1
        table, _ = readable_table(df)
        assert table.shape == df.shape
    assert checked > 60


@pytest.mark.parametrize("item", DEMO, ids=lambda item: item["question"][:40])
def test_saved_answer_shows(monkeypatch, item):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = AppTest.from_file(ASK_PAGE, default_timeout=60).run()
    app = app.selectbox[0].set_value(item["question"]).run()
    app = app.button[0].click().run()
    assert not app.exception
    if "declined" in item:
        assert item["declined"] in [box.value for box in app.info]
    else:
        sentence = answer_sentence(pd.DataFrame(item["rows"], columns=item["columns"]), item["question"])
        assert any(sentence in html.unescape(m.value) for m in app.markdown)


def brightness(color: str) -> float:
    parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def test_text_is_dark_enough_to_read():
    """WCAG asks for a contrast of at least 4.5 to 1 for normal text."""
    checked = 0
    for name, rules in re.findall(r"([^{}]+)\{([^{}]+)\}", CSS_RULES):
        text = re.search(r"(?<![-\w])color: (#[0-9a-f]{6})", rules)
        if not text or ".hero" in name:  # the header has white text on dark blue
            continue
        back = re.search(r"background: (#[0-9a-f]{6})", rules)
        light, dark = brightness(back.group(1) if back else "#f1f5f9"), brightness(text.group(1))
        assert (light + 0.05) / (dark + 0.05) >= 4.5, name.strip()
        checked += 1
    assert checked >= 10
