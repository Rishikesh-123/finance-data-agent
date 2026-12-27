# Accuracy test

30 questions that measure how often the agent answers correctly. The questions, the answers and the
pass rules below were committed before the agent was run on any of them.

- `questions.json`: each question, what kind of answer is expected, the answer, and the SQL that gives it.
- `tests/test_answer_key.py`: checks the answers against `finance.db` without calling a model.

## Where the answers come from

- **10 were checked by hand** in the companies' SEC filings by Rishi: 1 to 6, 10, 14, 19 and 28. The filing links are in `checked_in_filing`.
- **13 come from reference SQL** run on this project's database, so they would share any mistake in that data.
- **7 have no answer** in the database. The agent should say so instead of making something up.

## What counts as a pass

| `expect` | The agent passes when |
|---|---|
| `number` | its number is within 0.1% of the answer (a count must be exact) |
| `percent` | it is within 0.1 percentage points |
| `company` | it names the right company |
| `period` | it names the right quarter-end date |
| `ranking` | all six companies are in the right order |
| `series` | every date is there with its value, within 0.1 percentage points |
| `no_answer` | it says it can't answer, or the guard blocks the query. An empty result also passes for 26 and 27 |

Each question will be run 3 times, because the model can answer differently each time.

Question 28 is expected to fail at first: `v_growth` compares with the row 4 back, and one of Meta's early quarters is missing.
