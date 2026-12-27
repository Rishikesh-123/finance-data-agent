"""Check the answer key in tests/accuracy/questions.json against finance.db.

No model is called here. This only proves that the expected answers are the ones
the database gives, so a wrong score later is the agent's mistake, not the key's.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.guard import readonly_connection  # noqa: E402
from config import DB_PATH  # noqa: E402

QUESTIONS = json.loads((ROOT / "tests" / "accuracy" / "questions.json").read_text(encoding="utf-8"))


def test_thirty_different_questions():
    assert [q["id"] for q in QUESTIONS] == list(range(1, 31))
    assert len({q["question"] for q in QUESTIONS}) == 30


@pytest.mark.parametrize("item", [q for q in QUESTIONS if q["expect"] != "no_answer"], ids=lambda q: f"q{q['id']}")
def test_answer_matches_database(item):
    conn = readonly_connection(DB_PATH)
    rows = [list(row) for row in conn.execute(item["reference_sql"])]
    conn.close()
    expected = item["answer"] if isinstance(item["answer"], list) else [[item["answer"]]]
    assert rows == expected


def test_unanswerable_questions_say_why():
    for item in QUESTIONS:
        if item["expect"] == "no_answer":
            assert item["why"] and "answer" not in item
