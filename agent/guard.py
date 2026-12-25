"""Safety guard: the only gate between LLM-written SQL and your database.

TODO (you): implement both functions so tests/test_guard.py passes.
Rule from the plan: run only a single SELECT, on a read-only connection, with a row limit.
Tip: sqlglot (in requirements) can parse SQL so you aren't relying on regex alone.
"""
import sqlite3
from pathlib import Path


import sqlglot
from sqlglot import exp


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

def readonly_connection(db_path: Path) -> sqlite3.Connection:
    """Open SQLite read-only (hint: a file: URI with mode=ro)."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)
