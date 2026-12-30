"""Check the limits on live questions with a pretend AI. No model is called."""
import sqlite3
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent import live  # noqa: E402
from agent.ask import run_query  # noqa: E402
from agent.guard import UnsafeSQLError  # noqa: E402

PAGE = str(ROOT / "dashboard" / "pages" / "1_Ask_the_agent.py")
COUNTERS = []  # every DailyLimit a page makes
GOOD_SQL = "SELECT ticker, revenue FROM v_latest_rank ORDER BY revenue DESC"


def fake_ai(monkeypatch, sql, stop_reason="end_turn"):
    calls = []

    def ask_model(question, api_key=None):
        calls.append(question)
        if isinstance(sql, Exception):
            raise sql
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=sql)], stop_reason=stop_reason)

    monkeypatch.setattr(live, "ask_model", ask_model)
    return calls


@pytest.mark.parametrize(
    "sql, stop_reason, status",
    [
        (GOOD_SQL, "end_turn", "ok"),
        ("SELECT 'cannot answer from this data' AS note", "end_turn", "no_answer"),
        ("SELECT 999 AS apple_revenue", "end_turn", "no_answer"),  # made up: it reads no table
        ("DELETE FROM financials", "end_turn", "blocked"),
        ("SELECT * FROM sqlite_master", "end_turn", "blocked"),
        ("SELECT nothing FROM companies", "end_turn", "failed"),
        ("SELECT ticker FROM", "max_tokens", "failed"),
        ("", "refusal", "no_answer"),
        (anthropic.AnthropicError("down"), None, "unavailable"),
    ],
)
def test_every_outcome_has_a_status(monkeypatch, sql, stop_reason, status):
    fake_ai(monkeypatch, sql, stop_reason)
    assert live.answer_live("a question", "fake-key")["status"] == status


def test_endless_and_huge_queries_are_stopped():
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        run_query("WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM x) SELECT COUNT(*) FROM x")
    with pytest.raises(sqlite3.DataError, match="too big"):
        run_query("SELECT hex(zeroblob(250000000 + company_id)) FROM companies")
    with pytest.raises(UnsafeSQLError):
        run_query("SELECT * FROM pragma_table_info('companies')")


def test_daily_limit_starts_again_the_next_day():
    limit = live.DailyLimit(most=2)
    assert [limit.take(), limit.take(), limit.take()] == [True, True, False]
    assert limit.reached()
    limit.day = date(2000, 1, 1)
    assert limit.take()


@pytest.fixture
def page(monkeypatch):
    import streamlit as st

    st.cache_resource.clear()
    make = live.DailyLimit.__init__
    monkeypatch.setattr(live.DailyLimit, "__init__", lambda self, *args: (make(self, *args), COUNTERS.append(self))[0])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-key")
    return AppTest.from_file(PAGE, default_timeout=60)


def daily_count() -> int:
    """Questions used today, read from the page's own shared counter."""
    return COUNTERS[-1].used


def ask(app, question):
    app.text_input(key="live_question").set_value(question)
    return next(b for b in app.button if b.label == "Ask").click().run()


def test_visitor_gets_three_questions_then_a_thank_you(monkeypatch, page):
    calls = fake_ai(monkeypatch, GOOD_SQL)
    app = page.run()
    for number in range(1, 4):
        app = ask(app, f"question {number}")
        assert not app.exception
        assert len(calls) == number == daily_count()
    assert "Thanks for checking out this app" in app.success[0].value
    assert not app.text_input  # no box left to type in
    app = app.run()
    assert len(calls) == 3
    assert [b.label for b in app.button] == ["Show"]  # saved questions still work
    app = app.button[0].click().run()
    assert not app.exception and len(calls) == 3


def test_two_figures_get_two_charts(monkeypatch, page):
    fake_ai(monkeypatch, "SELECT ticker, revenue, operating_income FROM v_quarterly WHERE period_end = '2026-09-30'")
    app = ask(page.run(), "Compare revenue and operating income")
    assert not app.exception
    assert len(app.get("plotly_chart")) == 2


def test_a_problem_reaching_the_ai_does_not_use_up_a_question(monkeypatch, page):
    fake_ai(monkeypatch, anthropic.AnthropicError("down"))
    app = page.run()
    app = ask(app, "a question")
    assert daily_count() == 0  # nor one of today's questions for everyone
    assert "didn't use up a question" in app.warning[0].value
    assert any("3 of 3 questions left" in m.value for m in app.markdown)


def test_page_stops_asking_when_the_daily_limit_is_reached(monkeypatch, page):
    calls = fake_ai(monkeypatch, GOOD_SQL)
    monkeypatch.setattr(live.DailyLimit, "reached", lambda self: True)
    app = page.run()
    assert not app.text_input and not calls
    assert "come back tomorrow" in app.info[0].value


def test_without_a_key_only_saved_answers_show(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = AppTest.from_file(PAGE, default_timeout=60).run()
    assert not app.exception and not app.text_input
    assert [b.label for b in app.button] == ["Show"]
