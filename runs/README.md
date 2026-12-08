# Results

One folder per run. A run folder holds the assistant's answers, every grade and the reports built from them. Run
folders are not in git; only this file is.

## Runs on this machine

| Folder | Assistant asked on | Test cases | Chatbot score (95% range) | Pass / partial / fail | Write-up |
|---|---|---|---|---|---|
| `indexed-v2-full-20261105` | 5 Nov 2026 | 347 questions, 13 conversations | 0.602 (0.573 to 0.631) | 110 / 130 / 120 | `../docs/13-full-run-v2-20261105.md` |
| `indexed-v2-full-20261111` | 11 Nov 2026 | 347 questions, 13 conversations | 0.633 (0.605 to 0.660) | 115 / 141 / 104 | `../docs/14-full-run-v2-20261111.md` |
| `indexed-v2-full-20261113` | 13 Nov 2026 | 347 questions, 13 conversations | 0.700 (0.673 to 0.727) | 159 / 129 / 72 | `../docs/17-full-run-v2-20261113.md` |

The figures are those of each run's `report.xlsx` (Gates sheet). All three were graded against the designed set as
it stood that day and the index export of 3 Nov 2026. They have not been graded again after the goldens changed on
18 Nov, and none includes the live set.

## What to open

| File | For |
|---|---|
| `saathi-findings.html` | The short findings page: the score, what went wrong, examples |
| `saathi-detailed-report.html` | Everything, one tab per sheet |
| `findings_by_test_case.xlsx` | One row per test case, with columns for a reviewer |
| `report.xlsx` | All sheets: results, gates, guardrails, segments, cost |

The other files are the saved answers (`responses.jsonl`, `conversations.jsonl`; since 3 Dec 2026 the newest answer of
each test case is also kept in `golden/golden_dataset.json`, where the next run overwrites it) and grades (`results*.jsonl`,
`facts_split.jsonl`). Once a run's calls have been found in the bot's Langfuse traces (`../eval/import_traces.py`),
`from_traces.jsonl` holds each answer as its trace records it and the passages behind it (`retrieve_context`); the
run's answers are then read from there. `../eval/README.md`, section "Files", lists them all.

`answers-both-sets-20261204` (4 Dec 2026) is a run that only asked the bot (`run_all.sh --ask-only`): all 498
questions and 25 conversations of both sets, not graded. Its traces were imported the same day.

## Working with a run

```bash
cd ../eval
./build_reports.sh indexed-v2-full-20261113     # rebuild the reports from the saved grades: no cost, same numbers
./run_all.sh regrade-1 --answers-from indexed-v2-full-20261113   # grade the same answers afresh under a new name (judge cost)
```

A new run needs a new name: `./run_all.sh NAME` with a name already in use grades that run again and sets its earlier
grades aside.
