"""Plain-English question -> SQL -> table + chart.

Run:  python -m agent.ask "Which company grew revenue fastest last quarter?"

Steps:
 1. schema_text(): read table and view definitions from sqlite_master so the
    model sees exactly what exists.
 2. generate_sql(question): send schema + question to the LLM and ask for one
    SQLite SELECT only.
 3. run_query(sql): validate with agent.guard.validate_sql, run on readonly_connection.
 4. answer(question): the whole chain, plus agent.charts.choose_chart / draw.
"""
import sys
import pandas as pd

from agent.charts import choose_chart, draw

from dotenv import load_dotenv

from agent.guard import UnsafeSQLError, check_tables, check_typed_in, limited_connection, readonly_connection, validate_sql
from config import AGENT_ROW_LIMIT, DB_PATH, ROOT

load_dotenv(ROOT / ".env")
MODEL = "claude-sonnet-5-6"


PROMPT = """You write SQL for a SQLite database of quarterly financial results for six companies
(AAPL, MSFT, GOOGL, AMZN, META, NVDA), built from SEC filings.

Rules:
- Reply with ONE SQLite SELECT statement and nothing else. No explanation, no code fences.
- Prefer the views (names starting with v_) over the raw tables. They are already cleaned and joined.
- Money is in whole US dollars, not millions. Margins and growth are percentages (47.9 means 47.9%).
- Dates are text like '2025-09-27'. period_end is the last day of a quarter.
- Give columns readable names. For questions about time, include period_end and ORDER BY it.
- If the question cannot be answered from this data, return: SELECT 'cannot answer from this data' AS note

Database design:
{schema}

Question: {question}
"""

def schema_text() -> str:
    """Step 1: the definitions of every table and view, straight from the database."""
    conn = readonly_connection(DB_PATH)
    rows = conn.execute(
        "SELECT sql FROM sqlite_master "
        "WHERE type IN ('table', 'view') AND sql IS NOT NULL AND name NOT IN ('v_company_names', 'filings') "
        "ORDER BY type DESC, name"
    ).fetchall()
    conn.close()
    return "\n\n".join(row[0] for row in rows)

def ask_model(question: str, api_key: str | None = None):
    """Step 2: send the question to the model and return its whole reply."""
    import anthropic

    # Without api_key, the library finds the key from .env by itself.
    client = anthropic.Anthropic(api_key=api_key, timeout=60, max_retries=1)
    prompt = PROMPT.format(schema=schema_text(), question=question)
    return client.messages.create(
        model=MODEL,
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )

def sql_from(reply) -> str:
    """Step 3: keep only the text of the reply, which is the SQL."""
    return "".join(block.text for block in reply.content if block.type == "text")

def generate_sql(question: str) -> str:
    """Steps 2 and 3 together: question in, SQL out."""
    return sql_from(ask_model(question))

def run_query(sql: str):
    """Step 4: check the AI's SQL, then run it read-only."""
    safe_sql = validate_sql(sql, row_limit=AGENT_ROW_LIMIT)
    check_tables(safe_sql)
    check_typed_in(safe_sql)
    conn = limited_connection(DB_PATH)
    try:
        cursor = conn.execute(safe_sql)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
    finally:
        conn.close()
    return safe_sql, columns, rows

def answer(question: str):
    """The whole chain: question in, SQL + table + chart out."""
    sql = generate_sql(question)
    safe_sql, columns, rows = run_query(sql)
    df = pd.DataFrame(rows, columns=columns)

    kind = choose_chart(df)
    chart_path = None
    if kind != "table":
        out_dir = ROOT / "outputs" / "charts"
        out_dir.mkdir(parents=True, exist_ok=True)
        chart_path = out_dir / "latest.png"
        draw(df, kind, chart_path)
    return safe_sql, df, chart_path



def main(question: str) -> None:
    try:
        sql, df, chart_path = answer(question)
    except UnsafeSQLError as err:
        print(f"Blocked by the safety guard: {err}")
        return
    print("SQL:", sql)
    print()
    print(df.to_string(index=False))
    if chart_path:
        print()
        print("Chart saved to", chart_path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python -m agent.ask "your question"')
        sys.exit(1)
    main(" ".join(sys.argv[1:]))

