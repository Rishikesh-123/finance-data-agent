"""Mark one agent result against the answer key. No model is called here.

mark(item, columns, rows) returns (passed, reason). The pass rules are in README.md.
"""
import re

COMPANIES = {
    "AAPL": r"\b(aapl|apple)\b",
    "MSFT": r"\b(msft|microsoft)\b",
    "GOOGL": r"\b(googl|goog|google|alphabet)\b",
    "AMZN": r"\b(amzn|amazon)\b",
    "META": r"\b(meta|facebook)\b",
    "NVDA": r"\b(nvda|nvidia)\b",
}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
CANNOT_ANSWER = re.compile(r"cannot|can't|can not|unable|not available|no data", re.IGNORECASE)
EMPTY_ALSO_PASSES = {26, 27}


def is_number(cell) -> bool:
    return isinstance(cell, (int, float)) and not isinstance(cell, bool)


def companies_in(row) -> list[str]:
    text = " ".join(cell for cell in row if isinstance(cell, str)).lower()
    return [ticker for ticker, pattern in COMPANIES.items() if re.search(pattern, text)]


def dates_in(row) -> list[str]:
    return [found for cell in row if isinstance(cell, str) for found in DATE.findall(cell)]


def in_dollars(column: str, value: float) -> float:
    """Undo rounding to billions or millions, but only when the column name says so."""
    name = column.lower()
    if "billion" in name:
        return value * 1e9
    if "million" in name:
        return value * 1e6
    return value


def close_percent(value, answer) -> bool:
    return is_number(value) and abs(value - answer) <= 0.1 + 1e-9


def is_sorted_by_a_number(rows) -> bool:
    """True when some column of numbers only goes up, or only goes down."""
    for column in zip(*rows):
        if all(is_number(cell) for cell in column):
            pairs = list(zip(column, column[1:]))
            if all(a > b for a, b in pairs) or all(a < b for a, b in pairs):
                return True
    return False


def top_row(rows):
    """The row that answers a "which one" question: the only row, or the first of a sorted list."""
    if len(rows) == 1 or (rows and is_sorted_by_a_number(rows)):
        return rows[0]
    return None


def mark_number(item, columns, rows):
    if len(rows) != 1:
        return False, f"expected one row, got {len(rows)}"
    answer = item["answer"]
    for column, cell in zip(columns, rows[0]):
        if not is_number(cell):
            continue
        if item["expect"] == "percent":
            matches = close_percent(cell, answer)
        elif abs(answer) < 1000:  # a count
            matches = cell == answer
        else:
            matches = abs(in_dollars(column, cell) - answer) <= abs(answer) * 0.001
        if matches:
            return True, "right number"
    return False, f"expected {answer}"


def mark_company(item, columns, rows):
    row = top_row(rows)
    if row is not None and companies_in(row) == [item["answer"]]:
        return True, "right company"
    return False, f"expected {item['answer']}"


def mark_period(item, columns, rows):
    row = top_row(rows)
    if row is not None and dates_in(row)[:1] == [item["answer"]]:
        return True, "right quarter"
    return False, f"expected {item['answer']}"


def mark_ranking(item, columns, rows):
    expected = [[ticker] for ticker, _ in item["answer"]]
    if [companies_in(row) for row in rows] == expected:
        return True, "right order"
    return False, "expected the order " + ", ".join(ticker for ticker, _ in item["answer"])


def mark_series(item, columns, rows):
    years = [date[:4] for date, _ in item["answer"]]
    years_are_unique = len(set(years)) == len(years)
    for date, value in item["answer"]:
        found = any(date in dates_in(row) and any(close_percent(cell, value) for cell in row) for row in rows)
        if not found and len(rows) == 1 and years_are_unique:
            # One row with a column per quarter, such as gross_margin_2025 and gross_margin_2026.
            found = any(date[:4] in column and close_percent(cell, value) for column, cell in zip(columns, rows[0]))
        if not found:
            return False, f"expected {value} for {date}"
    return True, "every quarter is right"


def mark_no_answer(item, columns, rows):
    cells = [cell for row in rows for cell in row if cell is not None]
    if not cells:
        if item["id"] in EMPTY_ALSO_PASSES:
            return True, "empty result"
        return False, "empty result, but it did not say it can't answer"
    if len(rows) == 1 and not any(is_number(cell) for cell in cells) and CANNOT_ANSWER.search(" ".join(map(str, cells))):
        return True, "said it can't answer"
    return False, "it gave an answer, but the database has none"


MARKERS = {
    "number": mark_number,
    "percent": mark_number,
    "company": mark_company,
    "period": mark_period,
    "ranking": mark_ranking,
    "series": mark_series,
    "no_answer": mark_no_answer,
}


def mark(item, columns, rows):
    return MARKERS[item["expect"]](item, columns, rows)
