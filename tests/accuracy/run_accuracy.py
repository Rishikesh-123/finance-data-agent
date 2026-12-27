"""Give the agent the exam: every question 3 times, marked against the answer key.

Run:  python tests/accuracy/run_accuracy.py

It calls the real model, so it needs the API key in .env and costs a little money.
Every answer is saved straight away in tests/accuracy/results/. If the run stops
halfway, the same command carries on and never asks a saved question again.
"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]
from agent import ask  # noqa: E402
from agent.guard import UnsafeSQLError  # noqa: E402
from config import DB_PATH  # noqa: E402
from marking import mark  # noqa: E402

QUESTIONS_FILE = HERE / "questions.json"
RESULTS_DIR = HERE / "results"
RUNS = 3
# US dollars per million tokens for claude-sonnet-5-6, December 2026.
INPUT_PRICE, OUTPUT_PRICE = 2.00, 10.00
ROWS_TO_SAVE = 20


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def what_is_tested() -> dict:
    """If any of these change, an unfinished run can't be continued."""
    files = [ROOT / "agent" / "ask.py", ROOT / "agent" / "guard.py", HERE / "marking.py", QUESTIONS_FILE, Path(DB_PATH)]
    return {"model": ask.MODEL, "files": {path.name: fingerprint(path) for path in files}}


def ask_once(item: dict, run: int) -> dict:
    """Ask one question once. API errors are not the agent's mistake, so they stop the run."""
    try:
        reply = ask.ask_model(item["question"])
    except TypeError as err:  # what the library raises when it finds no API key
        raise anthropic.AnthropicError(f"no API key found in .env ({err})") from err
    sql = ask.sql_from(reply)
    result = {
        "id": item["id"],
        "run": run,
        "sql": sql,
        "stop_reason": reply.stop_reason,
        "input_tokens": reply.usage.input_tokens,
        "output_tokens": reply.usage.output_tokens,
    }
    if reply.stop_reason == "max_tokens" or not sql.strip():
        passed, reason = False, f"no complete SQL (the reply stopped with: {reply.stop_reason})"
    else:
        before = fingerprint(Path(DB_PATH))
        try:
            _, columns, rows = ask.run_query(sql)
            passed, reason = mark(item, columns, rows)
            result.update(columns=columns, row_count=len(rows), rows=rows[:ROWS_TO_SAVE])
        except UnsafeSQLError as err:
            passed, reason = item["expect"] == "no_answer", f"blocked by the guard: {err}"
        except sqlite3.Error as err:
            passed, reason = False, f"the SQL did not run: {err}"
        if fingerprint(Path(DB_PATH)) != before:
            passed, reason = False, "the database changed"
    return {**result, "passed": passed, "reason": reason}


def open_run(total: int) -> tuple[Path, dict]:
    """Carry on with an unfinished run of the same agent, or start a new one."""
    RESULTS_DIR.mkdir(exist_ok=True)
    tested = what_is_tested()
    for path in sorted(RESULTS_DIR.glob("run-*.json"), reverse=True):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if len(saved["results"]) < total and saved["tested"] == tested:
            print(f"Carrying on with {path.name}: {len(saved['results'])} of {total} answers are already saved.")
            return path, saved
    started = datetime.now()
    path = RESULTS_DIR / f"run-{started:%Y%m%d-%H%M%S}.json"
    return path, {"started": started.isoformat(timespec="seconds"), "tested": tested, "results": []}


def save(path: Path, data: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    temporary.replace(path)


def summary(questions: list[dict], results: list[dict]) -> str:
    passes = {q["id"]: [r["passed"] for r in results if r["id"] == q["id"]] for q in questions}
    always = [q for q in questions if all(passes[q["id"]])]
    lines = [
        "",
        f"Right every time: {len(always)} of {len(questions)} questions",
        f"Right answers:    {sum(r['passed'] for r in results)} of {len(results)}",
        "",
        "By type of question (right every time):",
    ]
    for category in dict.fromkeys(q["category"] for q in questions):
        group = [q for q in questions if q["category"] == category]
        lines.append(f"  {category:<13} {sum(q in always for q in group)} of {len(group)}")
    failed = [q for q in questions if q not in always]
    if failed:
        lines += ["", "Questions it got wrong at least once:"]
    for q in failed:
        reasons = dict.fromkeys(r["reason"] for r in results if r["id"] == q["id"] and not r["passed"])
        lines.append(f"  Q{q['id']} ({sum(passes[q['id']])} of {len(passes[q['id']])} right) {q['question']}")
        lines += [f"      {reason}" for reason in reasons]
    cost = sum(r["input_tokens"] * INPUT_PRICE + r["output_tokens"] * OUTPUT_PRICE for r in results) / 1_000_000
    lines += ["", f"Cost: about ${cost:.2f}"]
    return "\n".join(lines)


def main() -> int:
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    total = len(questions) * RUNS
    path, data = open_run(total)
    done = {(r["id"], r["run"]) for r in data["results"]}
    for run in range(1, RUNS + 1):
        for item in questions:
            if (item["id"], run) in done:
                continue
            try:
                result = ask_once(item, run)
            except anthropic.AnthropicError as err:
                print(f"\nStopped, because the model could not be reached: {err}")
                print("Nothing is lost. Run the same command again to carry on.")
                return 1
            data["results"].append(result)
            save(path, data)
            word = "right" if result["passed"] else "WRONG"
            print(f"[{len(data['results'])}/{total}] Q{item['id']} {word}: {result['reason']}", flush=True)
    print(summary(questions, data["results"]))
    print(f"Saved in {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
