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


def main(question: str) -> None:
    raise NotImplementedError


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]))
