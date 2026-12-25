"""Plain-English question -> SQL -> table + chart.

Run:  python -m agent.ask "Which company grew revenue fastest last quarter?"

TODO (you), in order:
 1. schema_text(): read table and view definitions from sqlite_master so the
    model sees exactly what exists.
 2. generate_sql(question): send schema + question to the LLM and ask for one
    SQLite SELECT only. Keep the prompt in this file so you can explain it.
 3. validate with agent.guard.validate_sql, run on readonly_connection.
 4. Print the table, then agent.charts.choose_chart / draw.
"""
import sys
import pandas as pd

from agent.charts import choose_chart, draw

from dotenv import load_dotenv

from agent.guard import UnsafeSQLError, readonly_connection, validate_sql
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
        "WHERE type IN ('table', 'view') AND sql IS NOT NULL AND name != 'v_company_names' "
        "ORDER BY type DESC, name"
    ).fetchall()
    conn.close()
    return "\n\n".join(row[0] for row in rows)

def generate_sql(question: str) -> str:
    """Step 3: ask the model for SQL."""
    import anthropic

    client = anthropic.Anthropic()  # finds the key from .env by itself
    prompt = PROMPT.format(schema=schema_text(), question=question)
    reply = client.messages.create(
        model=MODEL,
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in reply.content if block.type == "text")

def run_query(sql: str):
    """Step 4: check the AI's SQL, then run it read-only."""
    safe_sql = validate_sql(sql, row_limit=AGENT_ROW_LIMIT)
    conn = readonly_connection(DB_PATH)
    cursor = conn.execute(safe_sql)
    columns = [col[0] for col in cursor.description]
    rows = cursor.fetchall()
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

