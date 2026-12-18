"""Safety guard: the only gate between LLM-written SQL and your database.

TODO (you): implement both functions so tests/test_guard.py passes.
Rule from the plan: run only a single SELECT, on a read-only connection, with a row limit.
Tip: sqlglot (in requirements) can parse SQL so you aren't relying on regex alone.
"""
import sqlite3
from pathlib import Path


class UnsafeSQLError(ValueError):
    """Raised when generated SQL is not a single read-only SELECT."""


def validate_sql(sql: str, row_limit: int = 200) -> str:
    """Return a safe version of `sql` with a LIMIT of at most row_limit,
    or raise UnsafeSQLError. Must reject: more than one statement, anything
    that isn't SELECT (or WITH ... SELECT), and writes hidden inside it.
    """
    raise NotImplementedError


def readonly_connection(db_path: Path) -> sqlite3.Connection:
    """Open SQLite read-only (hint: a file: URI with mode=ro)."""
    raise NotImplementedError
