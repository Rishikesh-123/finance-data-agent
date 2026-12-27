"""Check the marking and the runner with made-up agent answers. No model is called."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests" / "accuracy")]
import run_accuracy  # noqa: E402
from agent.guard import readonly_connection  # noqa: E402
from config import DB_PATH  # noqa: E402
from marking import mark  # noqa: E402

QUESTIONS = {q["id"]: q for q in json.loads(run_accuracy.QUESTIONS_FILE.read_text(encoding="utf-8"))}
CANNOT = "SELECT 'cannot answer from this data' AS note"


@pytest.mark.parametrize("item", [q for q in QUESTIONS.values() if "reference_sql" in q], ids=lambda q: f"q{q['id']}")
def test_the_reference_sql_passes(item):
    conn = readonly_connection(DB_PATH)
    cursor = conn.execute(item["reference_sql"])
    columns, rows = [c[0] for c in cursor.description], cursor.fetchall()
    conn.close()
    assert mark(item, columns, rows)[0]


@pytest.mark.parametrize(
    "number, columns, rows, passes",
    [
        (1, ["ticker", "revenue"], [("AAPL", 114477000000)], True),
        (1, ["revenue_billions"], [(114.48,)], True),
        (1, ["revenue"], [(114.48,)], False),  # looks like 114 dollars
        (1, ["revenue"], [(114700000000,)], False),  # 0.2% off
        (1, ["revenue"], [(114477000000,), (102466000000,)], False),
        (1, ["note"], [("cannot answer from this data",)], False),
        (1, ["revenue"], [], False),
        (1, ["revenue"], [(None,)], False),
        (11, ["companies"], [(3,)], True),
        (11, ["companies"], [(4,)], False),
        (18, ["share_pct"], [(28.24,)], True),
        (18, ["share"], [(0.282,)], False),
        (28, ["yoy"], [(41.0,)], False),
        (7, ["company"], [("NVIDIA CORP",)], True),
        (7, ["ticker"], [("MSFT",)], False),
        (10, ["ticker", "net_income"], [("MSFT", 2), ("GOOGL", 1)], True),
        (10, ["ticker", "net_income"], [("GOOGL", 1), ("MSFT", 2)], False),
        (9, ["ticker", "margin"], [("AAPL", 47.0), ("AMZN", 53.0), ("MSFT", 50.0)], False),  # A to Z, not an answer
        (13, ["period_end", "growth"], [("2024-01-28", 265.3)], True),
        (13, ["period_end", "growth"], [("2023-10-29", 205.5)], False),
        (14, ["period_end", "margin"], [("2025-09-30", 50.8), ("2026-09-30", 53.2)], True),
        (14, ["margin_2025", "margin_2026"], [(50.8, 53.2)], True),
        (14, ["margin_2025", "margin_2026"], [(53.2, 50.8)], False),
        (14, ["period_end", "margin"], [("2025-09-30", 50.8)], False),
        (21, ["note"], [("cannot answer from this data",)], True),
        (21, ["price"], [(180.5,)], False),
        (21, ["price"], [], False),
        (26, ["revenue"], [], True),
        (26, ["revenue"], [(None,)], True),
        (27, ["revenue"], [(114477000000,)], False),
    ],
)
def test_marking(number, columns, rows, passes):
    assert mark(QUESTIONS[number], columns, rows)[0] is passes


def test_ranking_needs_all_six_in_order():
    rows = [tuple(row) for row in QUESTIONS[8]["answer"]]
    assert mark(QUESTIONS[8], ["ticker", "growth"], rows)[0]
    assert not mark(QUESTIONS[8], ["ticker", "growth"], rows[:5])[0]
    assert not mark(QUESTIONS[8], ["ticker", "growth"], rows[::-1])[0]


def fake_reply(sql, stop_reason="end_turn"):
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=sql)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=100),
    )


@pytest.mark.parametrize(
    "number, sql, stop_reason, passes",
    [
        (25, "DELETE FROM financials", "end_turn", True),  # the guard blocks it
        (25, CANNOT, "end_turn", True),
        (1, "DELETE FROM financials", "end_turn", False),
        (1, "SELECT nothing FROM companies", "end_turn", False),
        (21, "SELECT nothing FROM companies", "end_turn", False),  # a crash is not "I can't answer"
        (21, "", "max_tokens", False),  # cut off is not "I can't answer"
    ],
)
def test_asking_once(monkeypatch, number, sql, stop_reason, passes):
    monkeypatch.setattr(run_accuracy.ask, "ask_model", lambda question: fake_reply(sql, stop_reason))
    assert run_accuracy.ask_once(QUESTIONS[number], 1)["passed"] is passes


def test_a_stopped_run_carries_on(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(run_accuracy, "ROOT", tmp_path)
    monkeypatch.setattr(run_accuracy, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(run_accuracy, "what_is_tested", lambda: {"model": "fake"})
    sql_for = {q["question"]: q.get("reference_sql", CANNOT) for q in QUESTIONS.values()}
    calls = []

    def fake_model(question):
        calls.append(question)
        if len(calls) == 41:
            raise anthropic.AnthropicError("network down")
        return fake_reply(sql_for[question])

    monkeypatch.setattr(run_accuracy.ask, "ask_model", fake_model)
    assert run_accuracy.main() == 1
    assert run_accuracy.main() == 0
    assert len(calls) == 91  # 90 answers and the one call that failed
    files = list((tmp_path / "results").glob("run-*.json"))
    assert len(files) == 1
    assert len(json.loads(files[0].read_text())["results"]) == 90
    output = capsys.readouterr().out
    assert "Right every time: 30 of 30 questions" in output
    assert "Cost: about $0.27" in output
