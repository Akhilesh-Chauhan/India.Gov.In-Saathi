# Knowledge base of the evaluation framework

What the framework is, how it scores, what was decided and what each run found. The first documents were written on
4 Nov 2026 at the hand-over to the quality engineer; the others were added as the work went on. Every statement that
names a file can be checked against that file.

**New here?** Read the repository's `../README.md` (layout, quick start), then documents 5 and 6 (how a run works
and how it is scored), document 21 (the golden dataset, one JSON file since 3 Dec 2026), then the latest run write-up
(17) and document 20 (the live set and what is open).

## How the framework works and where it stands

| # | Document | Read it when you need |
|---|---|---|
| 5 | [05-evaluation-pipeline.md](05-evaluation-pipeline.md) | Collecting bot answers, grading, re-checking, checklist grading, reports (one command since 9 Nov 2026: `eval/run_all.sh`) |
| 6 | [06-metrics-and-scoring.md](06-metrics-and-scoring.md) | Every metric's exact rule and score (partial credit since 6 Nov 2026), derived columns, gates, the composite score that sets PASS / PARTIAL PASS / FAIL (9 Nov 2026), failure classes |
| 7 | [07-setup-and-runbook.md](07-setup-and-runbook.md) | Environment setup, secrets, commands for each workflow, costs, what was verified on 4 and 9 Nov 2026 |
| 8 | [08-reference.md](08-reference.md) | Guardrails G01-G16, personas, question types, codes, concept-note section map, glossary |
| 15 | [15-fixed-claim-lists-20261111.md](15-fixed-claim-lists-20261111.md) | Why Correctness & behaviour scores ran low, the fixed claim list per test case (`eval/claims.py`; the lists were in `*.claims.json` until 3 Dec 2026 and are inside `golden/golden_dataset.json` since; review workbook), the relaxed omission rule (QE, 11 Nov 2026), the review of all 347 lists, the effect on both full runs, cost |
| 18 | [18-index-refresh-20261118.md](18-index-refresh-20261118.md) | The index export of 18 Nov 2026 (830 sites, 34,259 pages) against the one of 3 Nov; how every golden was checked against it; the 39 test cases re-grounded or corrected (Aadhaar set after UIDAI's re-crawl, PM-KISAN, NSAP disability pension, PMAY-U 2.0, crop-insurance cut-off and others) with the reason for each; judgement calls for the QE and owner; earlier runs not graded again; points for the developers; live-website check of the text missing from the new export (19 Nov: UIDAI's main FAQ page lost 14 of 15 sections in the crawl, files in `archive/index-check-20261118/`) |
| 22 | [22-index-refresh-20261204.md](22-index-refresh-20261204.md) | The index export of 4 Dec 2026 (2,191 sites, 68,805 pages) against the one of 18 Nov; how all 523 test cases were re-checked (63 research and 13 refutation sub-agents, every quote looked up by script); the 102 expected answers changed, 45 with evidence re-pointed, 376 unchanged; the live check of 5 Dec 2026 that settled 15 groups of official sources that disagreed; the Aadhaar facts of 18 Nov; facts lost in the crawl, for the developers; the 96 claim lists drafted again and reviewed on 6 Dec (8 changed); QE sign-off of 6 Dec, the last 116 live-set claim lists reviewed, and the preparation of the next run (AWS session shorter than a run) |
| 20 | [20-live-set-20261130.md](20-live-set-20261130.md) | The live set: 151 questions (`L-001` to `L-151`) and 12 conversations (`L-MT-01` to `L-MT-12`) added to the golden workbook on 30 Nov 2026 from real users' questions. How the goldens were written, the QE's decisions of 30 Nov (all approved; "who is gandhi?" answered from sources; the name "Citizen Guide" is a failure; Uttar Pradesh ration figures kept), how the cases sit in the workbook, the framework changes (two test sets and three scores with the headline on the designed set, a card answered inside a conversation, sites of the export's `web-...` folders counted as available), and the list of points to check when the goldens are refreshed from the next index export |
| 21 | [21-single-golden-json-20261203.md](21-single-golden-json-20261203.md) | The golden dataset as one JSON file (QE decision, 3 Dec 2026): `golden/golden_dataset.json` is the only file the test cases are read from, with each question's claim list inside it; the workbook stays as the readable view. Also since that day the assistant's newest answer to each test case is saved in the file (`bot_response`, overwritten by the next run) as well as in `runs/<run>/`, and graded from the file. What is in the file, which check reads which field, how to change a test case, how the workbook is kept in step (`eval/golden_workbook.py`), and how the move was checked (reports of the 13 Nov run identical cell for cell) |
| 19 | [19-live-traffic-test-plan-20261120.md](19-live-traffic-test-plan-20261120.md) | Test plan and strategy for the live traffic (20 Nov 2026). Stream A, the audit of the live replies, is approved and complete (results in `../3-live-traffic/live-reply-audit/results/`, outside the repository); Stream B, the golden set expansion, is in the golden workbook since 30 Nov (document 20); Stream C is not approved. Contents: what the live traffic of 15 to 20 Nov shows (1,481 questions, 772 conversations), audit of the replies users got, expansion of the golden set from real questions, the RAGAS metrics and where each can be computed, phases, cost, risks and the decisions needed |
| 9 | [09-qe-handover-observations.md](09-qe-handover-observations.md) | Current state, known gaps, risks, stale documentation, suggested next steps |

## What the runs found

| # | Document | Read it when you need |
|---|---|---|
| 13 | [13-full-run-v2-20261105.md](13-full-run-v2-20261105.md) | Full evaluation run on the v2 workbook (5 Nov 2026): gates, per-check rates, why answers failed, findings for the developers, cost; 6 Nov updates (ground truth, link rule, partial-credit scores); 9 Nov updates (re-grade with scores, composite score) |
| 14 | [14-full-run-v2-20261111.md](14-full-run-v2-20261111.md) | Full run on the updated bot (11 Nov 2026): chatbot score 0.633 vs 0.602 on 5 Nov (a small measurable improvement since the golden corrections of 13 Nov), what changed (fewer "could not find", slower, links better), upstream errors at one user, the run first graded without the index export and what was corrected, the figures-check correction, the State written into four test cases on 12 Nov, the bot's question cards (what the framework replies, what the graders see; 12 Nov), the goldens corrected from the index supplement and from export evidence (13 Nov) |
| 16 | [16-index-drift-note-20261112.md](16-index-drift-note-20261112.md) | Note for the developers: the updated bot cites 69 pages outside the 3 Nov index export (evidence, list of pages, effect on the evaluation), the QE's decision to keep the 3 Nov export and the two APIs as the knowledge source for now, and the PM-KISAN goldens corrected from export evidence |
| 17 | [17-full-run-v2-20261113.md](17-full-run-v2-20261113.md) | Full run on the bot build of 13 Nov 2026: chatbot score 0.700 (0.673-0.727) vs 0.633 on 11 Nov and 0.602 on 5 Nov, paired +0.067 (+0.043 to +0.091), a clear improvement; gates still all missed; what changed in behaviour; the Bedrock 503 fault that night, the fix to the retry step (only failed checks are judged again) and the judge route moved to us-east-1; findings for the developers; QE decision of 14 Nov that the framework answers every question card (stand-in State when none is named), with the three State cards asked again |

## How the golden set came about (history)

These describe the October set and the steps from it to today's workbook. Several tools they name were removed on
1 Dec 2026 (next section).

| # | Document | Read it when you need |
|---|---|---|
| 1 | [01-project-overview.md](01-project-overview.md) | What the project is, who it serves, how it came to be, where it stands today |
| 2 | [02-architecture.md](02-architecture.md) | Components, data flow, file map, run-folder layout, external systems |
| 3 | [03-golden-dataset.md](03-golden-dataset.md) | How the 509 questions and 17 conversations were authored and built into the workbook |
| 4 | [04-golden-verification.md](04-golden-verification.md) | How every expected answer was tied to an official page (golden_check.py), the evidence format, sign-off, apply |
| 10 | [10-indexed-data-export.md](10-indexed-data-export.md) | The bot's live-index export (`citizen-guide-indexed-data/`, 3 Nov 2026): format, contents, and how far it can ground the golden set |
| 11 | [11-index-grounded-dataset.md](11-index-grounded-dataset.md) | The filtered dataset `golden_test_cases_indexed_20261104.xlsx`: how each test case was graded against the index export and the two UMANG APIs (myScheme search, all-services), the hand review of API facts, what was kept (139 queries, 1 scenario), site coverage (43 of 726), open points |
| 12 | [12-rewriting-partially-grounded-cases.md](12-rewriting-partially-grounded-cases.md) | The 220 partially grounded cases rewritten so every claim is grounded (208 queries, 12 scenarios, 1,358 quoted facts): briefs, authoring rules, quote and answer checks, the v2 workbook `golden_test_cases_indexed_v2_20261105.xlsx` (347 queries, 13 scenarios, 108 sites), rewrites pending owner sign-off |

## Clean-up of 8 Dec 2026

At the QE's request the framework was cleared again of what a future evaluation does not need. Documents written
earlier may still name these; they no longer exist (the code as it was is in `archive/cleanup-20261208/`):

| Removed | What it was | Use instead |
|---|---|---|
| `eval/test_judge.py` | Bedrock access test | `eval/judge.py --check` |
| `eval/checklist.py`, checklist columns and statuses in the reports | The October checklist grading | The composite score (document 6) |
| Re-check columns, section and flags (`regrade.json`, `--no-recheck`, `--single-run`) | Reports of a run asked again and merged by `recheck.py` (removed 1 Dec) | Grade the new answers as a new run |
| `eval/check_sources.py` | Filler of the workbook's 'Source Check' sheet; its host and fetch helpers | The helpers are in `eval/pages.py`; the sheet is filled by hand |
| `collect.py --import-workbook`, "Human:" columns, "Judge vs Human" sheet and tab | Answers and P/F grades typed by testers into the workbook | The reviewer spot-check (`findings_sheet.py --spot-check`, `--agreement`) |
| `eval/split_cost.py`, `build_reports.sh --shared`, `grading_cost.xlsx` | Cost moved out of the shared reports | `build_reports.sh --no-cost` |
| `eval/summarize_run.py`, `performance.xlsx` | Ungraded summary of a collected run | None |
| Matching an answer to its test case by question text | Guard against shifting ids (October) | Answers are matched by their id, which never changes |
| `data/citizen-guide-indexed-data_18112026/`, `data/api_snapshots/20261113/` | The earlier index export and API snapshot | The evaluation reads the newest: export of 4 Dec, snapshot of 5 Dec |
| `archive/`: restore points from before 3 Dec 2026 | Workbook copies before 18 Nov, 30 Nov and 3 Dec; the pre-restructure archive | Later restore points are still in `archive/` |

Also tidied: one shared reader for `.jsonl` files (`config.read_jsonl`) and one function for Test ID order
(`golden_set.by_test_id`) in place of several copies; the findings page no longer says the grading cost is "within
the approved USD 200", which was the October budget. Reports rebuilt before and after are identical apart from the
removed "Judge vs Human" parts and that sentence.

The same day the code was made faster and safer against a stopped step, with the same results: grades are saved as
they are made and an interrupted grading pass continues (`results.partial.jsonl`), files are written in one step,
the golden dataset refuses to be replaced by a far smaller one, and reports build in half the time. See
`eval/README.md`, "When a step is stopped".

## Layout of the repository since 1 Dec 2026

On 1 Dec 2026 the repository was rearranged into five folders and cleared of what a run does not need. Paths in these
documents were updated where a path still exists. Documents written earlier may still describe things as they were.

| Before | Now |
|---|---|
| `golden_test_cases_indexed_v2_20261105.xlsx` and `.claims.json` at the repository root | `golden/`. Since 3 Dec 2026 the evaluation reads `golden/golden_dataset.json`; the workbook is the readable view and the claims file is merged into the JSON (document 21) |
| `citizen-guide-indexed-data/` at the root | `data/citizen-guide-indexed-data_04122026/` since 5 Dec 2026 (the export of 4 Dec; the folder keeps its date; not in git). Before: `data/citizen-guide-indexed-data/` |
| `artifacts/data/api_snapshots/`, `artifacts/data/index_supplement/` | `data/api_snapshots/`, `data/index_supplement/` (no supplement at present) |
| `ingested-websites.csv` at the root, `eval/bot_sources.json` | `data/` |
| `eval/runs/<run>/` | `runs/<run>/` (not in git) |
| `eval/page_cache/` | `data/page_cache/` (not in git) |
| `artifacts/` (these documents) | `docs/` |
| `artifacts/scripts/fetch_api_snapshots.py`, `check_sources.py` and `guardrails.py` at the root | `eval/` |
| `golden-before-index-refresh-20261118/`, `golden-before-live-expansion-20261130/`, `golden-expansion/`, `index-check-20261118/` | `archive/` (on the QE's machine, not in git) |
| `live-traces/`, `live-reply-audit/`, `website-content-testing/`, `demo-queries/` | Outside the repository, in the QE's workspace folders `../3-live-traffic/` and `../2-functional-testing-and-release/` |

Removed on that day, because no further run needs them. All of it had been committed and is in git history (last in
commit `cc4d08ba`), except where noted:

- The October golden set and its tools: the builder scripts (`queries_*.py`, `build_golden_tests.py`,
  `conversations.py`, `parse_seed.py`, `index_seed.json`, `golden_verified.json`), the workbooks
  `golden_test_cases_final_20261028.xlsx` and `golden_test_cases_phase1.xlsx`, the check of expected answers against
  live pages (`eval/golden_check.py`, `golden_check.md`, `golden_audit.md`) and its evidence run
  `eval/runs/golden-20261027/` (documents 3 and 4 describe them).
- Three other workflows no saved run uses: the feature probes (`eval/validate_features.py`), the re-check of a run
  (`eval/recheck.py`, `recheck_compare.md`) and the tools of the October checklist grading
  (`eval/checklist_next_step.py`, `checklist_grader.md`). The uncommitted changes of 9 Nov to `recheck.py` and
  `validate_features.py` are not in git.
- The API snapshot of 5 Nov (`artifacts/data/api_snapshots/20261105/`), the architecture page
  `India.gov.in-architecture.html`, and the `playwright` line of `requirements.txt`.
- Never in git: the trial runs `selftest`, `pipeline-check-20261109` and `pipeline-check-20261112`.

Paths under `docs/data/` and `docs/scripts/` in documents 10 to 14 name the working material of building the v2 set
(grounding tables, rewrite batches, their scripts). The QE deleted it in November; only the API snapshots and
`fetch_api_snapshots.py` remain, now in `data/api_snapshots/` and `eval/`.

What is in git now: `golden/`, `data/` without the index export and the page cache, `eval/` without `eval/.env`,
`docs/`, and `runs/README.md`. The three full runs stay on the QE's machine under `runs/`.

## The story so far

**Today (1 Dec 2026).** The golden set is `golden/golden_test_cases_indexed_v2_20261105.xlsx`: 498 questions and 25
conversations in two sets, the designed set and the live set. Three full runs of the designed set are saved (chatbot
score 0.602 on 5 Nov, 0.633 on 11 Nov, 0.700 on 13 Nov). No run has included the live set. The goldens are due a
refresh when the next index export arrives. How it got here:

Saathi is the UMANG / India.gov.in citizen chatbot built by the NeGD team. This repository holds the quality
framework for it: a golden test set of 509 single questions and 17 multi-turn conversations, each with an expected
answer whose every key fact is tied to the exact words on a dated copy of an official government page, and a
DeepEval-based harness that asks the bot every question, grades each answer with rule-based checks plus Claude on
Amazon Bedrock as the judge, and turns the grades into gate checks, review workbooks and stakeholder pages.

The golden set is final (`golden_test_cases_final_20261028.xlsx`, signed off by the owner on 28 Oct 2026). The
evaluation harness has been exercised on earlier bot builds (runs on 16 and 19 Oct 2026, not in the repository) and
is ready to run again. The main open items are listed in document 9.

On 3 Nov 2026 the developers' export of the bot's live search index (31,650 pages, 283,560 chunks from 726 sites) was
added to the workspace; document 10 describes it and measures how much of the golden set it can ground (36% of test
cases have none of their verified source pages in the index).

On 4 Nov 2026 the developers confirmed that crawling permissions kept much of that content out of the bot. The golden
set was therefore filtered fact by fact against the export and against snapshots of the two UMANG APIs the bot also
reads for schemes and services (document 11): `golden_test_cases_indexed_20261104.xlsx` keeps the 139 queries and 1
conversation whose expected answers are fully grounded in the index or the API data, or test behaviour only. Run the
harness on it with `GOLDEN_WORKBOOK=` pointing at that file. (That is how it worked until 3 Dec 2026. The framework
now reads `golden/golden_dataset.json`, see document 21; `GOLDEN_DATASET=` points it at another dataset file.)

On 5 Nov 2026 the 220 partially grounded cases were rewritten so that every claim rests on quoted index text
(document 12). `golden_test_cases_indexed_v2_20261105.xlsx` holds 347 queries and 13 conversations; the 220 rewrites
are marked "PENDING" in the Owner sign-off column until the owner approves them.

On 30 Nov 2026 the workbook gained the live set (document 20): 151 questions and 12 conversations taken from what real
users asked the live assistant between 15 and 20 Nov. It now holds 498 questions and 25 conversations, and the reports
give a score for the designed set, the live set and both. The goldens are due a refresh when the next index export
arrives; document 20, section 6, lists what to check then.

## How to keep this knowledge base current

- When a workflow or rule changes in code, update the matching document here in the same change.
- Record each evaluation run's date, run name, bot build and headline numbers in document 9 (section "Run log").
- Dates in these documents are absolute (for example "28 Oct 2026"), never "last week".
