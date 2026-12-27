"""Compare every value in finance.db with the SEC facts it was built from.

data/sec_facts.csv is a copy of the SEC's own figures, saved by scripts/etl.py. The checks
below don't use the cleaning code, so a mistake there can't hide itself.
"""
import csv
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.guard import readonly_connection  # noqa: E402
from config import DB_PATH, SEC_FACTS_PATH  # noqa: E402

ONE_DAY = timedelta(days=1)


def read_facts() -> list[dict]:
    with open(SEC_FACTS_PATH, newline="", encoding="utf-8") as file:
        facts = list(csv.DictReader(file))
    for fact in facts:
        fact["start"], fact["end"] = date.fromisoformat(fact["start"]), date.fromisoformat(fact["end"])
        fact["val"] = int(fact["val"])
        fact["days"] = (fact["end"] - fact["start"]).days
    return facts


def read_stored(conn) -> list[dict]:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT ticker, metric_name AS metric, source_tag AS tag, period_start, period_end, value_usd AS val, filed "
        "FROM financials JOIN companies USING (company_id) JOIN metrics USING (metric_id)"
    )
    return [
        {**dict(row), "start": date.fromisoformat(row["period_start"]), "end": date.fromisoformat(row["period_end"])}
        for row in rows
    ]


def same_end(a: date, b: date) -> bool:
    """One Nvidia quarter was filed with two end dates, a day apart."""
    return abs(a - b) <= ONE_DAY


def group(items: list[dict]) -> dict:
    groups = {}
    for item in items:
        groups.setdefault((item["ticker"], item["metric"]), []).append(item)
    return groups


def mismatches(stored: list[dict], facts: list[dict]) -> tuple[list[str], int, int]:
    """Return the problems found, then how many values were reported and how many worked out."""
    problems, reported, worked_out = [], 0, 0
    facts_by_group, stored_by_group = group(facts), group(stored)
    for key, rows in stored_by_group.items():
        group_facts = facts_by_group[key]
        quarters = [f for f in group_facts if 80 <= f["days"] <= 100]
        years = [f for f in group_facts if 350 <= f["days"] <= 380 and f["form"] == "10-K"]
        for row in rows:
            name = f"{row['ticker']} {row['metric']} {row['period_end']}"
            same_quarter = [f for f in quarters if same_end(f["end"], row["end"])]
            if same_quarter:
                # Reported by the company: the newest filing wins.
                reported += 1
                newest = max(f["filed"] for f in same_quarter)
                allowed = {f["val"] for f in same_quarter if f["filed"] == newest}
            else:
                # Not reported on its own: the full year minus the other three quarters.
                worked_out += 1
                same_year = [f for f in years if f["end"] == row["end"]]
                newest = max((f["filed"] for f in same_year), default=None)
                allowed = set()
                for year in (f for f in same_year if f["filed"] == newest):
                    others = [r["val"] for r in rows if year["start"] <= r["start"] and r["end"] < year["end"]]
                    if len(others) == 3:
                        allowed.add(year["val"] - sum(others))
            if row["val"] not in allowed:
                problems.append(f"{name}: stored {row['val']}, SEC gives {sorted(allowed)}")
    return problems, reported, worked_out


@pytest.fixture(scope="module")
def facts():
    return read_facts()


@pytest.fixture(scope="module")
def stored():
    conn = readonly_connection(DB_PATH)
    rows = read_stored(conn)
    conn.close()
    return rows


def test_every_stored_value_matches_the_sec(stored, facts):
    problems, reported, worked_out = mismatches(stored, facts)
    assert problems == []
    assert reported + worked_out == len(stored) > 1600


def test_every_quarter_the_sec_has_is_stored(stored, facts):
    ends = {}
    for row in stored:
        ends.setdefault((row["ticker"], row["metric"]), []).append(row["end"])
    missing = [
        f"{f['ticker']} {f['metric']} {f['end']}"
        for f in facts
        if 80 <= f["days"] <= 100 and not any(same_end(f["end"], end) for end in ends[(f["ticker"], f["metric"])])
    ]
    assert missing == []


def test_changing_any_one_value_is_noticed(stored, facts):
    """Add one dollar to each stored value in turn. Every single change must be caught."""
    stored_by_group, facts_by_group = group(stored), group(facts)
    for key, rows in stored_by_group.items():
        for index, row in enumerate(rows):
            changed = rows[:index] + [{**row, "val": row["val"] + 1}] + rows[index + 1 :]
            problems, _, _ = mismatches(changed, facts_by_group[key])
            assert problems, f"{row['ticker']} {row['metric']} {row['period_end']} was changed and nobody noticed"
