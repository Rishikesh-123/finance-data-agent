"""Check that every stored figure points at the SEC filing it came from."""
import csv
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.ask import run_query, schema_text  # noqa: E402
from agent.guard import UnsafeSQLError, check_typed_in, readonly_connection  # noqa: E402
from config import DB_PATH, SEC_FACTS_PATH  # noqa: E402
from dashboard.filings import figures_in, filing_url, filings_for_answer  # noqa: E402


@pytest.fixture(scope="module")
def conn():
    connection = readonly_connection(DB_PATH)
    yield connection
    connection.close()


def test_the_parts_of_every_figure_add_up(conn):
    rows = conn.execute(
        "SELECT value_usd, (SELECT SUM(sign * p.value_usd) FROM filings p WHERE p.company_id = f.company_id "
        "AND p.metric_id = f.metric_id AND p.period_end = f.period_end) FROM financials f"
    ).fetchall()
    assert len(rows) > 1600
    assert all(stored == total for stored, total in rows)


def test_a_figure_has_one_filing_or_four(conn):
    counts = conn.execute(
        "SELECT COUNT(*), SUM(sign), MAX(CASE WHEN sign = 1 THEN form END) "
        "FROM filings GROUP BY company_id, metric_id, period_end"
    ).fetchall()
    assert {(parts, signs) for parts, signs, _ in counts} == {(1, 1), (4, -2)}
    assert {form for parts, _, form in counts if parts == 4} == {"10-K"}


def test_every_part_is_in_the_filing_it_names(conn):
    """Look each part up in the saved copy of the SEC's figures, by filing number."""
    with open(SEC_FACTS_PATH, newline="", encoding="utf-8") as file:
        facts = {
            (f["ticker"], f["metric"], f["start"], int(f["val"]), f["accn"], f["form"], f["filed"])
            for f in csv.DictReader(file)
        }
    parts = conn.execute(
        "SELECT ticker, metric_name, part_start, value_usd, accession, form, filed "
        "FROM filings JOIN companies USING (company_id) JOIN metrics USING (metric_id)"
    ).fetchall()
    assert [part for part in parts if part not in facts] == []


def test_link_address():
    assert filing_url("AAPL", "0000320193-24-000123") == (
        "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.htm"
    )


def test_the_ai_never_sees_the_filings_table():
    assert "filings" not in schema_text()  # so the prompt is the same one the accuracy test used
    with pytest.raises(UnsafeSQLError):
        run_query("SELECT accession FROM filings")


@pytest.mark.parametrize(
    "sql, quarters",
    [
        ("SELECT period_end, revenue FROM v_quarterly WHERE ticker = 'AMZN' AND period_end > '2026-01-01'", 3),
        ("SELECT ticker, period_end, revenue FROM v_latest_rank", 6),
        (  # a total over a range of quarters links them all
            "SELECT ticker, SUM(revenue) AS total, MIN(period_end) AS first_period_end, "
            "MAX(period_end) AS last_period_end FROM v_quarterly WHERE ticker = 'META' AND period_end LIKE '2025%' "
            "GROUP BY ticker",
            4,
        ),
        ("SELECT SUM(revenue) AS total FROM v_quarterly WHERE ticker = 'META'", 0),  # names no quarters
    ],
)
def test_answer_links_to_its_own_quarters(sql, quarters):
    _, columns, rows = run_query(sql)
    parts = filings_for_answer(pd.DataFrame(rows, columns=columns), sql)
    assert len(parts[["ticker", "period_end"]].drop_duplicates()) == quarters
    assert set(parts["figure"]) <= {"revenue"}


def test_margins_link_the_figures_they_are_made_from():
    assert figures_in("SELECT gross_margin_pct FROM v_margins") == {"revenue", "cost_of_revenue"}


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 999 AS apple_revenue FROM companies",
        "SELECT ticker, 999000000 + 1 AS revenue FROM companies",
        "SELECT ticker, '999 billion' AS revenue FROM companies",
        "SELECT x.revenue FROM (SELECT 999 AS revenue FROM companies) x",
        "SELECT ticker, (SELECT 999) AS revenue FROM companies",
        "SELECT ticker, '$1,234' AS revenue FROM companies",
        "SELECT ticker, '45.2%' AS margin FROM companies",
        "SELECT * FROM (SELECT 999), companies",
        "SELECT revenue FROM v_quarterly UNION ALL SELECT 999 FROM companies",
        "WITH t(v) AS (SELECT 999) SELECT v, ticker FROM t, companies",
        "SELECT MAX(999) AS revenue FROM companies",
        "WITH t(v) AS (VALUES (999)) SELECT v FROM t, companies",
    ],
)
def test_typed_in_numbers_are_refused(sql):
    with pytest.raises(UnsafeSQLError):
        run_query(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) AS companies FROM companies",
        "SELECT 'Nvidia' AS company, revenue FROM v_quarterly WHERE ticker = 'NVDA'",
        "SELECT ticker FROM companies c WHERE EXISTS (SELECT 1 FROM financials f WHERE f.company_id = c.company_id)",
        "SELECT '2026-09-30' AS period_end, SUM(revenue) AS revenue FROM v_quarterly WHERE period_end = '2026-09-30'",
        "SELECT m.gross_margin_pct FROM (SELECT 1) AS base LEFT JOIN v_margins m ON m.ticker = 'AMZN'",
        "SELECT ticker, revenue / 1000000000.0 AS revenue_billions FROM v_latest_rank",
    ],
)
def test_normal_queries_are_not_refused(sql):
    check_typed_in(sql)
    assert run_query(sql)[2]


def test_the_exam_query_blocked_by_mistake_now_runs():
    """Question 14, run 3 of the second exam. Its mark stays wrong, because that is what happened."""
    folder = ROOT / "tests" / "accuracy"
    results = json.loads((folder / "results" / "run-20261227-182825.json").read_text(encoding="utf-8"))["results"]
    result = next(r for r in results if r["id"] == 14 and r["run"] == 3)
    assert not result["passed"]
    assert run_query(result["sql"])[2] == [(50.8, 53.2, 2.4, "rose")]


def test_every_exam_miss_is_explained():
    folder = ROOT / "tests" / "accuracy" / "results"
    notes = json.loads((folder / "notes.json").read_text(encoding="utf-8"))
    for path in folder.glob("run-*.json"):
        results = json.loads(path.read_text(encoding="utf-8"))["results"]
        assert {str(r["id"]) for r in results if not r["passed"]} == set(notes[path.stem])


def test_an_internal_table_cannot_hide_behind_a_with_name():
    with pytest.raises(UnsafeSQLError):
        run_query("SELECT * FROM sqlite_master, (WITH sqlite_master AS (SELECT 1 AS x) SELECT x FROM sqlite_master)")
