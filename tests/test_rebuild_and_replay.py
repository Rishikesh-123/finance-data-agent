"""Rebuild the database and replay the agent's saved SQL. No model and no internet are needed."""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests" / "accuracy")]
from agent.ask import run_query  # noqa: E402
from agent.guard import UnsafeSQLError, readonly_connection  # noqa: E402
from config import DB_PATH, SEC_FACTS_PATH  # noqa: E402
from marking import mark  # noqa: E402
from scripts import etl  # noqa: E402

QUESTIONS = {q["id"]: q for q in json.loads((ROOT / "tests" / "accuracy" / "questions.json").read_text(encoding="utf-8"))}
RUNS = sorted((ROOT / "tests" / "accuracy" / "results").glob("run-*.json"))
DEMO = json.loads((ROOT / "dashboard" / "demo" / "answers.json").read_text(encoding="utf-8"))
PAGES = [ROOT / "dashboard" / "Overview.py", *sorted((ROOT / "dashboard" / "pages").glob("*.py"))]


def everything_in(conn) -> dict:
    names = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY name")]
    return {name: sorted(conn.execute(f"SELECT * FROM {name}").fetchall(), key=repr) for name in names}


def test_rebuilding_gives_the_same_database(monkeypatch, tmp_path):
    saved = readonly_connection(DB_PATH)
    # load() reads only the company names from the raw files, which are too big to commit.
    for ticker, name in saved.execute("SELECT ticker, name FROM companies"):
        (tmp_path / f"{ticker}.json").write_text(json.dumps({"entityName": name}))
    monkeypatch.setattr(etl, "RAW_DIR", tmp_path)
    rebuilt = sqlite3.connect(":memory:")
    etl.load(etl.clean(pd.read_csv(SEC_FACTS_PATH)), rebuilt)
    expected, actual = everything_in(saved), everything_in(rebuilt)
    saved.close()
    rebuilt.close()
    assert len(expected["financials"]) > 1600
    assert actual == expected


@pytest.mark.parametrize("path", RUNS, ids=lambda path: path.stem)
def test_saved_exam_answers_still_hold(path):
    """Run the SQL the agent wrote in the exam again: same rows, same marks."""
    for result in json.loads(path.read_text(encoding="utf-8"))["results"]:
        if "rows" not in result:
            continue  # the SQL was blocked or did not run
        _, columns, rows = run_query(result["sql"])
        name = f"Q{result['id']} run {result['run']}"
        assert [list(row) for row in rows[: len(result["rows"])]] == result["rows"], name
        assert len(rows) == result["row_count"], name
        assert mark(QUESTIONS[result["id"]], columns, rows)[0] == result["passed"], name


@pytest.mark.parametrize("item", DEMO, ids=lambda item: item["question"][:40])
def test_demo_answers_still_hold(item):
    if item["status"] != "ok":
        pytest.skip("the guard blocked this one, so there is no SQL to replay")
    _, columns, rows = run_query(item["sql"])
    assert columns == item["columns"]
    assert [list(row) for row in rows] == item["rows"]


@pytest.mark.parametrize("sql", ["DELETE FROM financials", "UPDATE financials SET value_usd = 0", "DROP TABLE companies"])
def test_changes_are_blocked_all_the_way(sql):
    with pytest.raises(UnsafeSQLError):
        run_query(sql)


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.stem)
def test_dashboard_page_opens(page):
    app = AppTest.from_file(str(page), default_timeout=60).run()
    assert not app.exception
