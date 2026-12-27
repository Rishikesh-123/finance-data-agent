"""Safety guard: the only gate between LLM-written SQL and your database.

Rule: run only a single SELECT, on a read-only connection, with a row limit.
sqlglot parses the SQL, so the check doesn't rely on matching text. Tests: tests/test_guard.py.
"""
import sqlite3
import time
from pathlib import Path


import sqlglot
from sqlglot import exp


ALLOWED_TABLES = {
    "companies", "metrics", "financials",
    "v_company_names", "v_revenue_by_quarter", "v_quarterly", "v_margins", "v_growth", "v_latest_rank",
}
MAX_SECONDS = 2  # a normal query takes a few milliseconds
MAX_CELL_BYTES = 10_000
MAX_COLUMNS = 30


class UnsafeSQLError(ValueError):
    """Raised when generated SQL is not a single read-only SELECT."""


def validate_sql(sql: str, row_limit: int = 200) -> str:
    """Return a safe version of `sql` with a LIMIT of at most row_limit,
    or raise UnsafeSQLError. Must reject: more than one statement, anything
    that isn't SELECT (or WITH ... SELECT), and writes hidden inside it.
    """
    if not sql or not sql.strip():
        raise UnsafeSQLError("empty query")

    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s is not None]
    except sqlglot.errors.SqlglotError as err:
        raise UnsafeSQLError(f"could not parse SQL: {err}") from err

    if len(statements) != 1:
        raise UnsafeSQLError("exactly one statement is allowed")

    root = statements[0]
    if not isinstance(root, (exp.Select, exp.Union)):
        raise UnsafeSQLError("only SELECT queries are allowed")

    for node in root.walk():
        if isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create)):
            raise UnsafeSQLError(f"{type(node).__name__} is not allowed")

        existing = root.args.get("limit")
    if existing is not None:
        try:
            if int(existing.expression.name) <= row_limit:
                return root.sql(dialect="sqlite")
        except ValueError:
            pass
    return root.limit(row_limit).sql(dialect="sqlite")


def tables_in(sql: str) -> set[str]:
    """Names of the real tables and views a query reads, without its own WITH names."""
    root = sqlglot.parse_one(sql, read="sqlite")
    own_names = {cte.alias.lower() for cte in root.find_all(exp.CTE)}
    return {table.name.lower() for table in root.find_all(exp.Table)} - own_names


def check_tables(sql: str) -> None:
    """Allow only this project's tables and views, not SQLite's internal ones."""
    # A WITH name may not copy an internal table's name, or it could hide a read of the real one.
    names = {table.name.lower() for table in sqlglot.parse_one(sql, read="sqlite").find_all(exp.Table)}
    if any(name.startswith(("sqlite_", "pragma_")) for name in names):
        raise UnsafeSQLError("the query reads something outside the finance tables")
    if tables_in(sql) - ALLOWED_TABLES:
        raise UnsafeSQLError("the query reads something outside the finance tables")


def check_typed_in(sql: str) -> None:
    """Refuse a column that holds a number the model typed in, next to columns read from a table.

    SELECT 999 AS apple_revenue FROM companies would look like a result from the database.
    This can't catch every made-up value: revenue * 0 + 999 still passes.
    """
    root = sqlglot.parse_one(sql, read="sqlite")
    if not tables_in(sql):
        return  # reads no table at all: agent/live.py never shows that as a result
    if root.find(exp.Values):
        raise UnsafeSQLError("typed-in rows are not allowed")
    for select in root.find_all(exp.Select):
        if isinstance(select.parent, exp.Exists):
            continue  # EXISTS (SELECT 1 ...) only asks whether a row is there
        for column in select.expressions:
            if column.find(exp.Column, exp.Star, exp.Count, exp.Window, exp.Subquery):
                continue
            typed = [text.name for text in column.find_all(exp.Literal)]
            if any(character.isdigit() for text in typed for character in text):
                raise UnsafeSQLError("a column holds only a typed-in number")


def limited_connection(db_path: Path) -> sqlite3.Connection:
    """A read-only connection that also stops slow queries and oversized results."""
    conn = readonly_connection(db_path)
    conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_CELL_BYTES)
    conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, MAX_COLUMNS)
    deadline = time.monotonic() + MAX_SECONDS
    # SQLite calls this every 10,000 steps. Returning True stops the query.
    conn.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
    return conn


def readonly_connection(db_path: Path) -> sqlite3.Connection:
    """Open SQLite read-only (hint: a file: URI with mode=ro)."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)
