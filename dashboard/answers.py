"""Turn a query result into a plain sentence and readable numbers, without asking the AI.

The sentence is built only from the rows the database returned, so it can't contain a
number the database didn't give. When the result has an unusual shape, the sentence just
points at the table.
"""
import re
from datetime import date

import pandas as pd

from agent.charts import TIME_COLUMNS
from dashboard.style import NAMES

COMPANY_COLUMNS = ("company", "ticker", "name")
MONEY_WORDS = ("revenue", "income", "cost", "profit", "sales", "usd")
COUNT_WORDS = ("companies", "quarters", "count", "number", "num", "rank", "rn")
SHORT_WORDS = {"yoy": "year-over-year", "avg": "average", "op": "operating", "num": "number of"}
COMPANY_WORDS = {name.lower(): name for name in NAMES.values()}  # amazon_share is about Amazon
UNIT_WORDS = {"usd", "pct", "percent", "points"}
# Different words for the same thing, so a question can be matched to a column name.
SAME_WORDS = {
    "grew": "growth", "grow": "growth", "grows": "growth", "growing": "growth", "grown": "growth",
    "change": "growth", "changed": "growth", "changes": "growth",
    "margins": "margin", "revenues": "revenue", "sales": "revenue", "sold": "revenue",
    "profits": "profit", "earned": "income", "earn": "income", "earnings": "income", "costs": "cost",
}
# Words in a column name that say nothing about which figure it is.
FILLER_WORDS = UNIT_WORDS | {"yoy", "year", "over", "total", "combined", "latest", "quarter", "quarterly", "of", "in", "the"}


def company_name(value) -> str:
    return NAMES.get(str(value), str(value))


def short_date(value) -> str:
    """2026-09-30 becomes Sep 30, 2026. Anything else is returned as it is."""
    try:
        day = date.fromisoformat(str(value)[:10])
    except ValueError:
        return str(value)
    return f"{day:%b} {day.day}, {day.year}"


def kind_of(column: str) -> str:
    """What a column holds, judged by its name: time, company, count, points, percent, money or other."""
    name = column.lower()
    words = re.split(r"[^a-z0-9]+", name)
    if name in TIME_COLUMNS or name == "year" or re.search(r"period_(end|start)", name) or words[-1] == "date":
        return "time"
    if name in COMPANY_COLUMNS:
        return "company"
    if words[0] in COUNT_WORDS or words[-1] in ("rank", "count", "included"):
        return "count"
    if "points" in words:
        return "points"
    if "pct" in words or "percent" in words:
        return "percent"
    if any(word in words for word in MONEY_WORDS):
        return "money"
    return "other"


def money(value: float) -> str:
    """114477000000 becomes $114.5 billion."""
    sign, size = "-" if value < 0 else "", abs(value)
    # The limits sit just below each step, so 999,960,000 reads $1.0 billion and not $1,000.0 million.
    for step, word in ((1e12, "trillion"), (1e9, "billion"), (1e6, "million")):
        if size >= step * 0.99995:
            return f"{sign}${size / step:,.1f} {word}"
    return f"{value:,.10g}"  # too small to be a dollar figure in this data, so claim no unit


def show_value(column: str, value) -> str:
    kind = kind_of(column)
    if kind == "company":
        return company_name(value)
    if kind == "time" or isinstance(value, str):
        return short_date(value)
    if kind == "percent":
        return f"{value:,.1f}%"
    if kind == "points":
        return f"{value:,.1f} points"
    if kind == "money":
        return money(value)
    return f"{value:,.10g}"


def label(column: str) -> str:
    """total_net_income_usd becomes Total net income."""
    if column in ("ticker", "company"):
        return "Company"
    if column == "period_end":
        return "Quarter ended"
    text = re.sub(r"(\d{4})_(\d\d)_(\d\d)", lambda m: f"({short_date('-'.join(m.groups()))})", column)
    text = re.sub(r"(\d+)_(pct|percent)\b", r"\1%", text)
    text = re.sub(r"_(\d{4})$", r"_in_\1", text)
    words = [SHORT_WORDS.get(word, word) for word in text.split("_") if word.lower() not in UNIT_WORDS]
    text = " ".join(COMPANY_WORDS.get(word, word) for word in words).strip() or column
    text = re.sub(r"^year ago (.+)", r"\1 year ago", text).replace(" year ago", " a year ago")
    return text[0].upper() + text[1:]


def lower_label(column: str) -> str:
    text = label(column)
    return text if text.split()[0] in NAMES.values() else text[0].lower() + text[1:]


def metric_columns(df: pd.DataFrame) -> list[str]:
    """The columns that hold figures, not ranks, counts, years or dates."""
    return [c for c in df.select_dtypes("number").columns if kind_of(c) not in ("time", "count", "company")]


def main_metric(df: pd.DataFrame, question: str = "") -> str | None:
    """The figure to talk about and to draw: the one the question names.

    Asking how revenue changed often returns revenue and its growth, and the answer is revenue.
    If the question names no figure, take the last one, where the AI usually puts the answer.
    """
    complete = [c for c in metric_columns(df) if df[c].notna().all()]
    if not complete:
        return None
    asked = set(re.findall(r"[a-z]+", question.lower()))
    company, time = company_column(df), time_column(df)
    over_time = time is not None and not (company and df[company].nunique() == len(df))
    if over_time:
        # "How did revenue change?" over several quarters asks for revenue itself, not for a growth rate.
        asked -= {"change", "changed", "changes"}
    asked = {SAME_WORDS.get(word, word) for word in asked}

    def score(column: str) -> float:
        words = {SAME_WORDS.get(w, w) for w in re.findall(r"[a-z]+", column.lower())} - FILLER_WORDS
        return len(words & asked) - 0.5 * len(words - asked)

    best = max(score(c) for c in complete)
    if best <= 0:
        return complete[-1]
    tied = [c for c in complete if score(c) == best]
    # "Revenue growth" fits revenue and yoy_growth_pct equally well, and means the growth.
    growth = [c for c in tied if "growth" in c.lower()]
    return (growth or tied)[-1]


def plain_words(text: str) -> set[str]:
    """The words of a question or a column name, with the usual names for each figure made the same."""
    text = re.sub(r"[^a-z]+", " ", text.lower())
    # "Cost of revenue" is a figure of its own, not a mention of revenue.
    text = re.sub(r"\bcosts? of (revenue|sales|goods sold)\b|\bcosts?\b", "costofrevenue", text)
    text = re.sub(r"\boperating profits?\b", "operating income", text)
    # Profit on its own means net income here, as opposed to gross or operating profit, or a margin.
    text = re.sub(r"(?<!operating )(?<!gross )(?<!net )\b(profits?|earnings|income)\b(?! margin)", "net income", text)
    text = re.sub(r"\bnet (profits?|earnings)\b(?! margin)", "net income", text)
    return {SAME_WORDS.get(word, word) for word in text.split()}


def asked_metrics(df: pd.DataFrame, question: str = "") -> list[str]:
    """Every figure the question names, in table order. With fewer than two, just the main one."""
    main = main_metric(df, question)
    if main is None:
        return []
    asked = plain_words(question)
    named = []
    for column in metric_columns(df):
        words = plain_words(column) - FILLER_WORDS
        if words and words <= asked and df[column].notna().all():
            named.append(column)
    # "Revenue growth" is one figure. "Revenue and growth" is two.
    if any("growth" in c.lower() for c in named):
        two = r"\b(revenues?|sales)\s*(,|&|and\b|plus\b)|\b(growth|grew|grow)\s*(,|&|and\b|plus\b)[^,&]*\b(revenues?|sales)\b"
        if not re.search(two, question.lower()):
            return [main]
    return named if len(named) > 1 and main in named else [main]


def company_column(df: pd.DataFrame) -> str | None:
    return next((c for c in df.columns if kind_of(c) == "company"), None)


def time_column(df: pd.DataFrame) -> str | None:
    return next((c for c in df.columns if c in TIME_COLUMNS or c == "year"), None)


def join_words(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def when(row: pd.Series) -> str:
    """The dates in a one-row answer, as the end of a sentence."""
    first = next((c for c in row.index if re.match(r"(first|earliest)_period_end", c)), None)
    last = next((c for c in row.index if re.match(r"(last|latest)_period_end", c)), None)
    if first and not last and "period_end" in row.index:
        last = "period_end"
    if first and last and pd.notna(row[first]) and pd.notna(row[last]):
        return f"for quarters that ended from {short_date(row[first])} to {short_date(row[last])}"
    if "period_end" in row.index and pd.notna(row["period_end"]):
        return f"in the quarter that ended {short_date(row['period_end'])}"
    return ""


def one_row_sentence(df: pd.DataFrame) -> str:
    row = df.iloc[0].dropna()
    if row.empty:
        return "The database has no figure for this."
    figures = [c for c in metric_columns(df) if c in row.index]
    company = company_column(df)
    who = company_name(row[company]) if company in row.index else None
    if not figures:
        if len(row) == 1 and who:
            return f"{who}."
        return "; ".join(f"{label(c)}: {show_value(c, row[c])}" for c in row.index) + "."
    # Three figures is as much as one sentence can carry. The rest are one click away.
    said = [f"{lower_label(c)} was {show_value(c, row[c])}" for c in figures[:3]]
    text = join_words(said)
    text = f"{who}'s {text}" if who else text[0].upper() + text[1:]
    dates = when(row)
    if dates:
        text += (" " if len(said) == 1 else ", ") + dates
    return text + "."


def from_to(rows: pd.DataFrame, metric: str, time: str, who: str) -> str:
    ordered = rows.sort_values(time)
    start, end = ordered.iloc[0], ordered.iloc[-1]
    return (
        f"{who} went from {show_value(metric, start[metric])} ({short_date(start[time])}) "
        f"to {show_value(metric, end[metric])} ({short_date(end[time])})."
    )


def compare_companies(df: pd.DataFrame, metrics: list[str], company: str) -> str | None:
    """Who is highest and lowest on each of several figures. None when there is a tie."""
    parts = []
    for metric in metrics:
        top, low = df.loc[df[metric].idxmax()], df.loc[df[metric].idxmin()]
        if (df[metric] == top[metric]).sum() > 1 or (df[metric] == low[metric]).sum() > 1:
            return None
        most, least = show_value(metric, top[metric]), show_value(metric, low[metric])
        first, last = company_name(top[company]), company_name(low[company])
        if len(df) == 2:
            parts.append(f"{first} has the higher {lower_label(metric)}, {most} against {last}'s {least}.")
        else:
            parts.append(f"{first} has the highest {lower_label(metric)}, {most}, and {last} has the lowest, {least}.")
    return ("" if len(df) == 2 else f"Of these {len(df)} companies, ") + " ".join(parts)


def changes_over_time(rows: pd.DataFrame, metrics: list[str], time: str, who: str) -> str:
    """How each of several figures moved between the first and last date, in one sentence."""
    ordered = rows.sort_values(time)
    start, end = ordered.iloc[0], ordered.iloc[-1]
    moves = [
        f"{lower_label(m)} went from {show_value(m, start[m])} to {show_value(m, end[m])}" for m in metrics
    ]
    text = f"Between {short_date(start[time])} and {short_date(end[time])}, "
    return text + (f"{who}'s " if who else "") + join_words(moves) + "."


def answer_sentence(df: pd.DataFrame, question: str = "") -> str:
    """Say what the rows show, in plain sentences that cover every figure the question names."""
    if len(df) == 1:
        return one_row_sentence(df)
    metrics = asked_metrics(df, question)
    metric, company, time = main_metric(df, question), company_column(df), time_column(df)
    fallback = f"The answer has {len(df)} rows. They are in the table below."
    if metric is None:
        return fallback
    if company and df[company].nunique() == len(df):
        if len(metrics) > 1:
            return compare_companies(df, metrics, company) or fallback
        top, low = df.loc[df[metric].idxmax()], df.loc[df[metric].idxmin()]
        if (df[metric] == top[metric]).sum() > 1 or (df[metric] == low[metric]).sum() > 1:
            return fallback
        ends = ("higher", "lower") if len(df) == 2 else ("highest", "lowest")
        return (
            f"Of these {len(df)} companies, {company_name(top[company])} has the {ends[0]} {lower_label(metric)}, "
            f"{show_value(metric, top[metric])}. {company_name(low[company])} has the {ends[1]}, "
            f"{show_value(metric, low[metric])}."
        )
    if time is None or df[time].isna().any():
        return fallback
    if company is None:
        if len(metrics) > 1 and df[time].is_unique:
            return changes_over_time(df, metrics, time, "")
        return from_to(df, metric, time, label(metric)) if df[time].is_unique else fallback
    # Up to three companies over time: one short sentence each. More than that is easier to see in the chart.
    groups = [rows for _, rows in df.groupby(company, sort=False)]
    if len(groups) > 3 or any(len(rows) < 2 or not rows[time].is_unique for rows in groups):
        return fallback
    if len(metrics) > 1:
        return " ".join(
            changes_over_time(rows, metrics, time, company_name(rows[company].iloc[0])) for rows in groups
        )
    return " ".join(
        from_to(rows, metric, time, f"{company_name(rows[company].iloc[0])}'s {lower_label(metric)}") for rows in groups
    )


def readable_table(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """The same rows with company names, plain headings and money in billions or millions.

    Also returns the number format for each column, so the numbers stay numbers and still sort.
    """
    table, formats = {}, {}
    for column in df.columns:
        values, name, kind = df[column], label(column), kind_of(column)
        if name in table:  # two columns can become the same words, such as revenue and revenue_usd
            name = column
        is_number = pd.api.types.is_numeric_dtype(values)
        if kind == "company":
            values = values.map(company_name, na_action="ignore")
        elif not is_number:
            values = values.map(short_date, na_action="ignore") if kind == "time" else values
        elif kind == "percent":
            formats[name] = "%.1f%%"
        elif kind == "points":
            formats[name] = "%.1f"
            name_with_unit = f"{name} (points)"
            formats[name_with_unit] = formats.pop(name)
            name = name_with_unit
        elif kind == "money" and values.abs().max() >= 1e6:
            step, unit = (1e9, "B") if values.abs().max() >= 1e9 else (1e6, "M")
            values = values / step
            formats[name] = f"$%.{1 if values.abs().max() >= 10 else 2}f{unit}"
        elif kind == "time":
            formats[name] = "%d"
        table[name] = values
    return pd.DataFrame(table), formats
