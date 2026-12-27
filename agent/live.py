"""Answer a visitor's own question on the public dashboard, within limits.

Every live question costs money, so there are three limits:
 1. QUESTIONS_PER_VISIT for each visit (the page counts them, and reloading it starts a new visit),
 2. QUESTIONS_PER_DAY for all visitors together (DailyLimit below),
 3. a spending cap on the API account itself, set by its owner.
"""
import json
import sqlite3
import threading
from datetime import datetime, timezone

import anthropic

from agent.ask import ask_model, run_query, sql_from
from agent.guard import UnsafeSQLError, tables_in

QUESTIONS_PER_VISIT = 3
QUESTIONS_PER_DAY = 50
MAX_QUESTION_LENGTH = 300


class DailyLimit:
    """Count live questions from all visitors. The count restarts each day (UTC) and when the app restarts."""

    def __init__(self, most: int = QUESTIONS_PER_DAY):
        self.most = most
        self.day = None
        self.used = 0
        self.lock = threading.Lock()  # two visitors can ask at the same moment

    def _new_day(self) -> None:
        today = datetime.now(timezone.utc).date()
        if today != self.day:
            self.day, self.used = today, 0

    def reached(self) -> bool:
        with self.lock:
            self._new_day()
            return self.used >= self.most

    def give_back(self) -> None:
        """Return a question that never got an answer because the AI could not be reached."""
        with self.lock:
            self._new_day()
            self.used = max(0, self.used - 1)

    def take(self) -> bool:
        """Use up one question. False means none are left today."""
        with self.lock:
            self._new_day()
            if self.used >= self.most:
                return False
            self.used += 1
            return True


def answer_live(question: str, api_key: str) -> dict:
    """Question in, result out. "status" says what happened:

    ok            the SQL ran, and columns and rows hold the result
    no_answer     the database can't answer this
    blocked       the safety guard stopped the SQL
    failed        the SQL was incomplete, broken or too slow
    unavailable   the AI could not be reached
    """
    result = _answer(question, api_key)
    # One line per question in the app's private log, so its owner can review what was asked.
    print("live question:", json.dumps({key: result.get(key) for key in ("question", "status", "sql")}), flush=True)
    return result


def _answer(question: str, api_key: str) -> dict:
    result = {"question": question, "sql": None}
    try:
        reply = ask_model(question, api_key=api_key)
    except anthropic.AnthropicError as err:
        print("live question failed:", type(err).__name__, flush=True)
        return {**result, "status": "unavailable"}
    if reply.stop_reason == "refusal":
        return {**result, "status": "no_answer"}
    sql = sql_from(reply)
    if reply.stop_reason == "max_tokens" or not sql.strip():
        return {**result, "status": "failed"}
    result["sql"] = sql
    try:
        safe_sql, columns, rows = run_query(sql)
    except UnsafeSQLError:
        return {**result, "status": "blocked"}
    except sqlite3.Error:
        return {**result, "status": "failed"}
    result["sql"] = safe_sql
    # A query that reads no table can only repeat what the model made up, so it is never shown as a result.
    if not tables_in(safe_sql):
        return {**result, "status": "no_answer"}
    return {**result, "status": "ok", "columns": columns, "rows": [list(row) for row in rows]}
