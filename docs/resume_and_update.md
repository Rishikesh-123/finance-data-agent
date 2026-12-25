# Résumé line and update to Sandra and Peter (drafts for Rishi to edit)

Only keep a claim if it is true when you send it. The notes in [brackets] say what must be true first.

## Résumé options

- Built a pandas ETL that turned 6,200 SEC filing facts into 1,579 clean quarterly rows in SQLite, with SQL views for
  margins and year-over-year growth (window functions), and, with AI assistance, a text-to-SQL agent behind a
  tested read-only guard.
  [True today if you wrote clean()/load() and the first views, which you did. "With AI assistance" keeps it honest and
  interviewers respect it.]

- Cleaned SEC filings for 6 tech companies (deduplication, derived Q4, 12 documented data problems) and designed a
  3-table SQLite schema; found and documented a missing quarter per company with SQL quality checks.
  [True today.]

Do NOT write "hand-checked against filings" until you have done the two checkboxes in docs/case_study.md.
Do NOT write that you built the guard or agent alone: you can say you built it with AI assistance, and be ready to explain how the guard works.

## Update to Sandra and Peter (short; edit, then send it yourself)

Subject: Finance Data Agent project, update

Hi Sandra and Peter,

A quick update on my project. I am building a tool that answers finance questions in plain English from SEC filings.
You type something like "Which company grew revenue fastest last quarter?" and it returns the SQL it used, a table and a chart.

What is done: the data pipeline for six large tech companies (about 1,600 clean quarterly rows, cleaned and loaded by code I wrote),
SQL views for margins and growth, and a safety layer so the AI can only run read-only queries. I used Claude as a tutor and
pair programmer, and I can walk you through every part.
One honest limit: each company has one quarter missing in the SEC data, which I documented and test for.

The code is here: <link to repo>. [Add "and a short case study: <link>" once it is published.]
I would value 10 minutes of feedback if you have time this week.

Thanks,
Rishi
