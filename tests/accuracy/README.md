# Accuracy test

30 questions that measure how often the agent answers correctly. The questions, the answers and the
pass rules below were committed before the agent was run on any of them.

- `questions.json`: each question, what kind of answer is expected, the answer, and the SQL that gives it.
- `run_accuracy.py`: asks the agent every question 3 times and marks the results.
- `marking.py`: the pass rules below, as code.
- `tests/test_answer_key.py` and `tests/test_marking.py`: check the answers and the marking without calling a model.

## Run it

```
python tests/accuracy/run_accuracy.py
```

It needs the API key in `.env`. A full run is 90 calls to the model and costs about $1 at most.
Each answer is saved in `results/` straight away. If the run stops, the same command carries on from there.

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

Each question is run 3 times, because the model can answer differently each time.

Details of the marking, also decided before the first run:

- A `number` or `percent` must come back as one row. Extra columns are fine. A column named billions or millions is converted to dollars.
- For `company` and `period`, a sorted list also counts if the right answer is its first row.
- For `no_answer`, a result with only blank cells counts as empty.
- SQL that fails to run, or a reply that is cut off before it finishes, is always wrong.
- A network or API key problem is not a wrong answer. It stops the run.

Before the first run, question 28 was expected to fail: `v_growth` compares with the row 4 back, and one of Meta's early quarters is missing.

## Results

| Run | Right answers | Right every time | Wrong |
|---|---|---|---|
| [December 27, 2026, second run](results/run-20261227-182825.json) | 88 of 90 | 28 of 30 | 14, once: the app's own check blocked a right query by mistake (fixed after this run). 23, once: the reply was cut off |
| [December 27, 2026, first run](results/run-20261227-154401.json) | 89 of 90 | 29 of 30 | 25, once. It refused, but in words the marking doesn't accept |

Why each miss happened is also in `results/notes.json`, which the app's About page shows.

Question 28 passed all 3 times in the first run. The agent didn't use `v_growth`. It found the quarter one year earlier by its date and worked out the growth itself. The view was corrected between the two runs.
