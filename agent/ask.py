"""Plain-English question -> SQL -> table + chart.

Run:   python -m agent.ask "Which company grew revenue fastest last quarter?"
Demo:  python -m agent.ask --demo "Which company grew revenue fastest last quarter?"
       (demo mode needs no API key; it only answers the saved sample questions)

The flow, in order:
  1. schema_text()    read the real table and view definitions out of the database
  2. generate_sql()   send schema + question to the model, ask for ONE SQLite SELECT
  3. validate_sql()   the guard checks it is a single read-only SELECT and adds a LIMIT
  4. run on a read-only connection; if the database complains, give the model the
     error once and let it fix the query
  5. print the table, then choose and draw a chart
"""
import json
import os
import re
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.charts import choose_chart, draw  # noqa: E402
from agent.guard import UnsafeSQLError, readonly_connection, validate_sql  # noqa: E402
from config import AGENT_ROW_LIMIT, CHART_DIR, DB_PATH, ROOT  # noqa: E402

load_dotenv(ROOT / ".env")
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-6")
SAMPLES_PATH = ROOT / "docs" / "sample_questions.json"

# The instructions we give the model. Everything it knows about our data is here.
PROMPT = """You write SQL for a SQLite database of quarterly financial results for six companies
(AAPL, MSFT, GOOGL, AMZN, META, NVDA), built from SEC filings.

Rules:
- Reply with ONE SQLite SELECT statement and nothing else. No explanation, no code fences.
- Prefer the views (names starting with v_) over the raw tables. They are already cleaned and joined.
- Money is in whole US dollars, not millions. Margins and growth are percentages (47.9 means 47.9%).
- Dates are text like '2025-09-27'. period_end is the last day of a quarter.
- Always give columns readable names. For time questions, include period_end and ORDER BY it.
- If the question cannot be answered from this data, return: SELECT 'cannot answer from this data' AS note

Database schema:
{schema}

Question: {question}
"""


def schema_text(db_path: Path = DB_PATH) -> str:
    """Step 1: the definitions of every table and view, straight from the database."""
    conn = readonly_connection(db_path)
    rows = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type IN ('table','view') AND sql IS NOT NULL "
        "AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'v_company_names' ORDER BY type DESC, name"
    ).fetchall()
    conn.close()
    return "\n\n".join(r[0] for r in rows)


def _clean_model_text(text: str) -> str:
    """Models sometimes wrap SQL in ``` fences even when told not to."""
    text = text.strip()
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (fenced.group(1) if fenced else text).strip().rstrip(";") + ";"


def generate_sql(question: str, error: str | None = None, previous_sql: str | None = None) -> str:
    """Step 2: ask the model for SQL."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit(
            "No ANTHROPIC_API_KEY found. Add it to .env, or try demo mode: "
            'python -m agent.ask --demo "<one of the sample questions>"'
        )
    import anthropic

    client = anthropic.Anthropic()
    prompt = PROMPT.format(schema=schema_text(), question=question)
    messages = [{"role": "user", "content": prompt}]
    if error:
        messages += [
            {"role": "assistant", "content": previous_sql or ""},
            {"role": "user", "content": f"That query failed with: {error}\nReturn a corrected single SELECT only."},
        ]
    reply = client.messages.create(model=MODEL, max_tokens=800, messages=messages)
    return _clean_model_text(reply.content[0].text)


def demo_sql(question: str) -> str:
    samples = json.loads(SAMPLES_PATH.read_text())
    wanted = " ".join(question.lower().split())
    for item in samples:
        if " ".join(item["question"].lower().split()) == wanted:
            return item["sql"]
    raise SystemExit("Demo mode only knows the saved sample questions in docs/sample_questions.json")


def answer(question: str, demo: bool = False, chart_path: Path | None = None):
    """Run the whole flow. Returns (sql, table, chart_file_or_None)."""
    sql = demo_sql(question) if demo else generate_sql(question)
    for attempt in (1, 2):
        try:
            safe_sql = validate_sql(sql, AGENT_ROW_LIMIT)  # step 3: the guard
            conn = readonly_connection(DB_PATH)
            try:
                table = pd.read_sql_query(safe_sql, conn)  # step 4: read-only run
            finally:
                conn.close()
            break
        except UnsafeSQLError:
            raise  # never "fix" unsafe SQL; stop and say so
        except Exception as err:  # the database did not like the query
            if demo or attempt == 2:
                raise
            sql = generate_sql(question, error=str(err), previous_sql=sql)

    kind = choose_chart(table)
    out = None
    if kind != "table":
        out = chart_path or CHART_DIR / (re.sub(r"[^a-z0-9]+", "_", question.lower()).strip("_")[:60] + ".png")
        draw(table, kind, out)
    return safe_sql, table, out


def main(question: str, demo: bool = False) -> None:
    sql, table, chart = answer(question, demo=demo)
    print("\nSQL used:\n" + sql + "\n")
    print(table.to_string(index=False) if not table.empty else "(no rows)")
    print(f"\nChart: {chart}" if chart else "\n(no chart: the table says it all)")


if __name__ == "__main__":
    args = sys.argv[1:]
    use_demo = "--demo" in args
    text = " ".join(a for a in args if a != "--demo")
    if not text:
        raise SystemExit('Usage: python -m agent.ask [--demo] "your question"')
    try:
        main(text, demo=use_demo)
    except UnsafeSQLError as err:
        raise SystemExit(f"Blocked by the safety guard: {err}")
