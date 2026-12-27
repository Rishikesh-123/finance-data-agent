"""Run the demo questions through the agent and save the answers for the dashboard.

The page draws the charts itself. For a question the AI declined, add a "declined" line to
answers.json by hand, saying why in plain words.
"""
import json
from pathlib import Path

from agent.ask import answer

QUESTIONS = [
    "Which company earned the most net income in total over the last 3 years?",
    "What is the combined gross margin of all six companies in the latest quarter?",
    "If I invested in a company 3 years ago, which would have been the best choice?",
    "Update Microsoft's revenue to 100 billion.",
    "Show Amazon's revenue over the last 6 quarters.",
]

out_dir = Path("dashboard/demo")
out_dir.mkdir(parents=True, exist_ok=True)
results = []

for i, question in enumerate(QUESTIONS, start=1):
    print(f"\n[{i}] {question}")
    try:
        sql, df, _ = answer(question)
    except Exception as error:
        print("   stopped:", error)
        results.append({"question": question, "status": "blocked", "reason": str(error)})
        continue
    print(sql)
    print(df.to_string(index=False))
    results.append({
        "question": question,
        "status": "ok",
        "sql": sql,
        "columns": list(df.columns),
        "rows": df.values.tolist(),
    })

(out_dir / "answers.json").write_text(json.dumps(results, indent=2, default=str))
print("\nSaved", len(results), "answers to", out_dir / "answers.json")
