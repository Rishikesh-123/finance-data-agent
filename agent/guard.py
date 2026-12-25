"""Safety guard: the only gate between LLM-written SQL and your database.

Three layers, any one of which would stop most damage:
  1. validate_sql parses the text and allows ONE read-only SELECT, nothing else.
  2. It forces a LIMIT, so a question can never dump the whole database.
  3. readonly_connection opens the file read-only, so even a mistake in 1 and 2
     cannot change data.
"""
import sqlite3
from pathlib import Path

import sqlglot
from sqlglot import exp

from config import AGENT_ROW_LIMIT


class UnsafeSQLError(ValueError):
    """Raised when generated SQL is not a single read-only SELECT."""


# Anything that writes, changes structure or reaches outside the database.
_FORBIDDEN = tuple(
    getattr(exp, name)
    for name in (
        "Insert", "Update", "Delete", "Drop", "Create", "Alter", "Merge",
        "Command", "Pragma", "Attach", "Detach", "Transaction", "Commit",
        "Rollback", "Set", "TruncateTable",
    )
    if hasattr(exp, name)
)
_FORBIDDEN_FUNCTIONS = {"LOAD_EXTENSION", "READFILE", "WRITEFILE"}


def validate_sql(sql: str, row_limit: int = AGENT_ROW_LIMIT) -> str:
    """Return a safe version of `sql` with a LIMIT of at most row_limit,
    or raise UnsafeSQLError."""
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

    # Walk every part of the query, including CTEs and subqueries, looking for writes.
    for node in root.walk():
        if isinstance(node, _FORBIDDEN):
            raise UnsafeSQLError(f"{type(node).__name__} is not allowed")
        if isinstance(node, exp.Func):
            # Unknown functions (like load_extension) are 'Anonymous' and carry their own name.
            name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
            if name.upper() in _FORBIDDEN_FUNCTIONS:
                raise UnsafeSQLError(f"function {name} is not allowed")

    return _with_limit(root, row_limit).sql(dialect="sqlite")


def _with_limit(root: exp.Expression, row_limit: int) -> exp.Expression:
    """Add LIMIT row_limit, or lower an existing LIMIT that is bigger."""
    existing = root.args.get("limit")
    if existing is not None:
        try:
            current = int(existing.expression.name)
        except (ValueError, AttributeError):
            current = None
        if current is not None and current <= row_limit:
            return root
    return root.limit(row_limit, copy=True)


def readonly_connection(db_path: Path) -> sqlite3.Connection:
    """Open SQLite read-only: writes raise sqlite3.OperationalError."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)
