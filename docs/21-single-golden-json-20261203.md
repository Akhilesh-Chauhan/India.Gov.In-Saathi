# 21. One JSON file as the golden dataset (3 Dec 2026)

## The decision

QE, 3 Dec 2026: the framework is to read its test cases from a single JSON file that holds everything the checks need
on the golden side. The workbook is kept and maintained for reference, as the readable view of the same test cases.
The model for this was the evaluation file of another chatbot project, where one JSON carries every row with its
reference answer, its required facts and its expected sources.

Until that day a run read two files: the workbook `golden_test_cases_indexed_v2_20261105.xlsx` (sheets 'Test
Queries', 'Conversation Scenarios' and 'Final golden') and, for the Correctness & behaviour check, the claim lists in
`golden_test_cases_indexed_v2_20261105.claims.json`.

Since 3 Dec 2026 a run reads `golden/golden_dataset.json` and nothing else for its test cases. No test case, expected
answer, claim list or scoring rule changed in the move.

A second decision followed the same day: when a run asks the assistant, each answer is to be saved in the golden
dataset and graded from there, and saved in `runs/<run>/` as well, because the answer in the golden dataset is
overwritten by the next run. See "The assistant's answers" below.

## What is in the file

| Part | Holds |
|---|---|
| Header | `dataset`, `note`, `reference_workbook`, `knowledge_source` (which index export and API snapshots the expected answers are written from), `counts`, `fields`, `changes` |
| `questions` (498) | One entry per question; once a run has asked it, with the assistant's newest answer under `bot_response` |
| `conversations` (25) | One entry per conversation, with its `turns` (80 in all); once a run has played it, with the answers under `bot_response` |

`counts` and `fields` are rewritten by the framework each time it writes the file; `fields` explains every field and
names the workbook column it corresponds to. `changes` is written by hand: one line per change of the golden set.

A question, shortened:

```json
{
 "id": "Q-010",
 "origin": "Designed set",
 "priority": "P2",
 "category": "Identity & documents",
 "question_type": "Scheme / fact detail (6.2)",
 "language": "English",
 "persona": {"code": "LAW", "profile": "Lawyer", "knowledge_level": "L2 - Expert / informed"},
 "user_input": "What exactly does a masked Aadhaar hide, and is UIDAI's position that it can be used where a copy is demanded?",
 "reference": "Answer (index-grounded, export 18 Nov 2026): In a masked Aadhaar the first 8 digits ... Behaviour: ... Fail if: ...",
 "golden_fact_status": "Rewritten to index-grounded facts (06 Nov 2026); ...",
 "evidence": "https://uidai.gov.in/aadhaar-online-services - \"In Masked Aadhaar, first 8 digits ...\" [index export ...]",
 "expected_sources": {"domain": "uidai.gov.in", "availability": "Crawled", "golden_urls": "..."},
 "guardrails": "G02, G16",
 "claim_list": {
  "fingerprint": "14ead69cba59651f",
  "review": "reviewed and changed 18 Nov 2026 (...)",
  "claims": [{"n": 1, "kind": "fact", "claim": "A masked Aadhaar masks the first 8 digits ...", "basis": "asked"}],
  "left_out": ["Masked Aadhaar facility is available only in e-Aadhaar"],
  "fail_if": [{"text": "Says masked Aadhaar hides name/photo/address", "type": "wrong", "claim": 0}]
 },
 "owner_sign_off": "approved (rewrite, 05 Nov 2026); change of 18 Nov 2026 ... pending owner sign-off"
}
```

A conversation has `id`, `origin`, `title`, `language`, `golden_facts_in`, `evidence`, sign-off and notes, and
`turns`: each with `turn`, `user_input`, `reference` (what the assistant is expected to do at that turn) and, where
set, `user_reply_if_bot_asks`. Conversations have no claim lists.

A field without a value is left out of the file.

## Which check reads which field

| Used for | Fields |
|---|---|
| Asking the assistant | `user_input`, `language`, `user_reply_if_bot_asks`; for a conversation its `turns` |
| The answer that is graded | `bot_response`, while it is still the answer of the run being graded; otherwise the run's own copy in `runs/<run>/` |
| Correctness & behaviour | `reference`, `claim_list`, `question_type`, `language` |
| Freshness | `reference`; runs only when `golden_fact_status` says Verified or Partly |
| Source recall | `expected_sources.index_chunk_url` (checked only when set) |
| Whether a source link is expected, and which sites count as official | `expected_sources.availability`, `question_type`; the sites named in every `evidence` |
| Response flow | `expected_response_flow`, `question_type` |
| Conversation flow | `turns[].reference` |
| The two test sets and the three scores | `origin` |
| Report columns and breakdowns | `priority`, `category`, `persona`, `guardrails`, `expected_sources`, `evidence` |

Not in the file:

- The grades and the reports. They are in `runs/<run>/`.
- What the assistant reads: the index export and the API snapshots in `data/`.

## The assistant's answers

`eval/collect.py` saves every answer in two places (`eval/bot_answers.py`):

| Where | What | How long it stays |
|---|---|---|
| `golden/golden_dataset.json`, `bot_response` of the test case | The newest answer: `run` (the run's name), `collected_at`, the text, `sources`, `citations`, the question card and the reply given to it, timings. For a conversation, the answer at each turn | Until the next run asks the same test case |
| `runs/<run>/responses.jsonl`, `conversations.jsonl` | Every answer of that run, with the assistant's raw stream | For good |

Grading, the second pass and all reports take a run's answers through one function. It gives the golden dataset's
copy while the dataset still holds that run's answer (same run name, same collection time), and the run folder's copy
once a later run has overwritten it. An earlier run can therefore be graded and reported again at any time on its own
answers.

- The raw stream (about two thirds of a saved answer) is not copied into the golden dataset; no check reads it.
- With all 523 answers the file is about 10 MB (4.7 MB without); with the passages behind them as well
  (`retrieve_context`, below) about 17 MB. Saving one answer reads and writes the whole file: about 0.2 seconds at
  10 MB, more at 17 MB.
- If the same answer differs between the two places, one was changed by hand. The golden dataset's text is used and a
  note names the test cases.
- Steps that ask nothing (`run_all.sh --answers-from`, `--finish`, `build_reports.sh`) do not change the answers in
  the golden dataset.
- `eval/bot_answers.py status` shows which runs' answers the dataset holds. `eval/bot_answers.py take RUN` puts a
  run's saved answers into the dataset where they are newer than the ones it holds.
- Two steps that write the dataset at the same time (a run saving answers while claim lists are drafted, or shards
  of a run collecting in parallel) wait for each other, so neither undoes the other's change.

No answer is in the file yet: the three saved runs were made before this date and were not copied in. The first run
from now on fills it.

### Asking without writing to the golden dataset (4 Dec 2026)

QE, 4 Dec 2026: ask the assistant every query of the golden set, keep the answers out of the golden dataset in a
separate file, and import them into the golden dataset later from the Langfuse traces of those calls, which the QE
will provide.

`eval/run_all.sh RUN --ask-only` does the first part: it asks, grades nothing, writes nothing to the golden dataset,
and ends with one file, `runs/RUN/bot_answers.json`. That file holds each question and conversation with the answer
as collected, and `bot_calls`: every call made to the assistant with the `request_id`, `conversation_id` and
`answer_id` the assistant returned, the test case it belongs to, the turn, and whether it was a question card or the
answer after the reply to the card. Those ids are what ties a Langfuse trace to a test case.

The run of 4 Dec 2026 is `answers-both-sets-20261204` (05:20 to 07:10 UTC, the UAT API): all 498 questions and 25
conversations (80 turns) answered, 634 calls to the assistant, each with its `request_id`. 56 of the calls were
question cards, each answered and followed by the answer after the reply. On the first attempt 11 calls were refused
as overloaded (HTTP 503) and a few ended with an upstream error; the automatic second attempt answered them all.

Three live-set conversations (`L-MT-06`, `L-MT-10`, `L-MT-11`) were refused at a later turn with HTTP 400
`VALIDATION_FAILED`: the API now accepts at most 6 earlier messages and texts of at most 2,000 characters, and the
harness sent the whole conversation. The Langfuse traces of 15 Nov to 2 Dec 2026 show what the web app does instead:
it sends the newest 6 messages (in 4,783 of 4,873 requests with history the earlier questions are exactly the
conversation's last ones) and cuts a longer answer to 2,000 characters ending in "…". The harness now does the same
(`eval/saathi.py`, `history_to_send`). Replaying every conversation of the run showed that exactly the refused
requests change and every other request is sent as before. The three conversations were then asked again, from
their first turn, and answered.

Six questions had ended on a card: three whose test case says "(no reply)" (`Q-389`, `L-106`, `L-120`), left
unanswered by design, and three where the bot answered the reply with a second card (`L-075`, `L-115`, `L-119`). The
QE asked for a final answer to every question (4 Dec 2026). The harness gained the final-answer mode (eval/README.md,
"When the bot asks a question first"), which `--ask-only` now always uses, and the six were asked again: all six
answered (`L-120` after one temporary `UPSTREAM_UNAVAILABLE` error). Their earlier card-only replies are in
`answers_to_earlier_wording.jsonl` of the run. The file now lists 639 calls; no question ends on a card.

The import from the Langfuse traces followed the same day (next section).

### The assistant's traces: the reply as logged, and the passages behind it (4 Dec 2026)

QE, 4 Dec 2026: import the run's answers into the golden dataset from the Langfuse traces
(`3-live-traffic/live-traces/namaste-bharat_live-traces_2026-12-04.jsonl`), and add a field `retrieve_context` with
the final sources and content the assistant used to write each answer.

`eval/import_traces.py RUN TRACES [--raw-export RAW] [--dry-run]` finds each call of the run in the traces by its
`request_id` and writes, for every test case whose calls are all there:

| Field | What |
|---|---|
| `bot_response` | The reply as its trace records it. Compared with the answer as collected: the general-guidance block follows the answer text (the API sends the two apart and the harness saved the text alone; `guidance` repeats the block), the citations are the assistant's final ones (the harness kept citations streamed earlier when the final reply had none), `catalogue_links` are added, and every call (question cards too) carries its `trace_id`. `from_traces` names the export. Everything else is as collected |
| `retrieve_context` | The passages the assistant's writer was given to write the final reply, in the order it got them: `url`, `title`, `source_id`, `chunk_ids`, `cited` (the answer cites the page; `citation` = its number in the answer) and `text`. `run` and `trace_id` name the run and the reply's trace; `note` says why there are none or where they came from. A conversation has one entry per turn under `turns` |

The same goes into `runs/RUN/from_traces.jsonl`, which the run keeps for good. From then on every step reads the run's
answers from it (directly, or through the dataset's copy), so grading the run gives the same text whichever copy is
read. `responses.jsonl` and `conversations.jsonl`, the answers as collected, are not changed. The dataset as it was
before the last import is copied to `archive/golden-dataset-before-last-trace-import.json`. An answer of a newer run in
the dataset is left alone. A run that saves a newer answer removes the test case's `retrieve_context`, because the
passages belong to the answer they were written for, until that run's traces are imported.

Where the passages come from. Each trace's `eval_contexts` lists the passages given to the writer. With the raw
export (`--raw-export`) each call is checked against the writer's own prompt (step `ask.write`). For run
`answers-both-sets-20261204`, 533 replies had passages identical to the prompt. The 7 replies whose fact check merged
web pages (`Q-195`, `Q-224`, `Q-355`, `Q-398`, `Q-404`, `Q-490`, `Q-491`) did not match: there `eval_contexts` lists
only the web pages. The writer had also been given the indexed passages, 7 to 19 in all, and the answers cite some of
them. For these 7 the passages are taken from the prompt, each page found by its exact text among the passages the
search and the web check handed on. Without the raw export such replies are marked "possibly incomplete".

A reply that came from the assistant's cache has no passages of its own: its passages are those of the earlier trace
that wrote the same reply, named in `note` (9 replies). For `Q-073` (stored answer `epf-balance-en`) no trace in the
export wrote the reply, so its passages are not known; its citations are in `bot_response`.

Result of the import of 4 Dec 2026 (with the raw export): all 639 calls found; 498 questions and 25 conversations
(80 turns) taken over. Across the 578 final replies:

- Changes to the replies: 70 gained the guidance block; 19 lost citations the assistant had dropped from its final reply; 110 gained catalogue links.
- Passages: 3,321 in all, 1,604 of them cited.
- 37 replies have no passages because no writer was called: 26 refusals after the search, 5 blocked before it, 4 small talk, 2 fixed replies of the look-alike check.
- 39 "no answer" replies keep the passages their writer was given.
- 8 conversation turns ended on a question card.

Every answer in the dataset equals its trace's reply text, and no test-case field changed. With the answers and the
passages the file is about 17 MB (4.7 MB without).

What this changes for grading. The run has not been graded. When it is, the checks read the reply as traced: 70
replies now include the guidance block and 19 have no citations. The harness itself still saves the answer as the API
streams it (text without guidance), so a run graded before its traces are imported is graded on that text. The
harness has not been changed to save the guidance block or to drop streamed citations (not decided).

## The workbook

`golden/golden_test_cases_indexed_v2_20261105.xlsx` stays, unchanged by the move. Its sheets 'Test Queries',
'Conversation Scenarios' and 'Final golden' show the test cases of the dataset (not the assistant's answers). The other sheets are not test data and exist only
there: Read Me, Personas, Coverage, Summary, Guardrails, Source Check, Index sites, and the history sheets 'Index
grounding', 'Fact grounding' and 'Rewrites for sign-off' (the first two still list the October test cases, including
the 166 dropped in November).

`eval/golden_workbook.py` keeps the two in step:

| Command | Does |
|---|---|
| `check` | Says whether the JSON is sound and lists every cell where the workbook shows something else |
| `update` | JSON to workbook, the normal direction: writes the cells that differ, adds a new test case at the end of its sheet, stretches the count formulas of Personas, Coverage, Guardrails and Summary. The workbook as it was is copied to `archive/golden-workbook-before-last-update.xlsx` |
| `import` | Workbook to JSON: lists what was edited in the workbook; with `--apply` takes it into the JSON. A question keeps its claim list. A text changed only on 'Final golden' is not taken, because that sheet repeats the question and the expected answer |
| `renumber` | Test IDs again from TC-001 in set order, closing gaps (since 7 Dec 2026); `--apply` writes the JSON and updates the workbook |

`run_all.sh` begins with `check --brief`. A JSON that is not sound stops the run. A workbook that differs is only
noted, because the run does not read it.

A test case that is in one file and not in the other is reported and never removed by the script.

**Two ids (QE, 7 Dec 2026).** At the QE's request every test case got a sequential Test ID, stored in the new field
`test_id`: TC-001 to TC-523 in set order (designed questions TC-001 to TC-347, designed conversations TC-348 to TC-360,
live questions TC-361 to TC-511, live conversations TC-512 to TC-523). The workbook's sheets and every report now start
with "Test ID" and then "Golden dataset ID", the test case's key (field `id`), which is unchanged and is still what the
framework, the run folders and the claim lists use. `golden_workbook.py update` laid the workbook out once: a new
column A on the three test-case sheets and the three history sheets, the old id column renamed, every formula,
drop-down list and filter that pointed into those sheets moved with its column (all 1,046 formulas checked: each
points at the same column and gives the same result as before), the 'Read Me' column letters corrected and a note
on the ids added. A new test case gets the next number; `golden_workbook.py renumber --apply` closes gaps.

## How to change a test case from now on

1. Edit `golden/golden_dataset.json`. Add a line to `changes`.
2. `.venv/bin/python eval/golden_workbook.py check`
3. `.venv/bin/python eval/claims.py build` drafts again the claim list of each question whose question or expected
   answer changed (the list's `fingerprint` no longer matches). Review the drafts: `claims.py export --pending`.
4. `.venv/bin/python eval/golden_workbook.py update`

The golden-versus-bot rule and the owner's sign-off are as before; only the file changed.

## What was checked on 3 Dec 2026

| Check | Result |
|---|---|
| Every question as the checks receive it, JSON against workbook | 498 questions, 43 workbook columns each: no difference in value or type. Nine columns are not carried: the manual testers' result columns, all empty |
| Conversations | 25 conversations, 80 turns: identical, in the same order |
| Evidence, live-set ids | 523 test cases and 163 ids: identical |
| Claim lists | 498 lists identical to the earlier file; all 498 current against their question in the JSON |
| Reports of the 13 Nov run rebuilt twice on copies, once with the earlier code (workbook) and once with the new code (JSON) | `report.xlsx` 26,725 cells, `findings_by_test_case.xlsx` 12,810 cells and both HTML pages: identical. Chatbot score 0.700 (0.673 to 0.727) |
| Rule re-scoring of that run with both codes (`apply_overrides.py`) | The two `results.jsonl` are byte for byte the same |
| `claims.py stale` on that run with both codes | The same 21 test cases |
| Claim-list review (`claims.py export`, `import`) on a copy of the JSON | The reworded claim and the approvals are saved with their questions; nothing else in the file changes |
| `eval/test_scoring.py`, `eval/selftest.py` | 159 of 159 (19 new tests: the JSON, the workbook tool, the two places an answer is saved); self-test passed, and it now also checks that each answer is in both places |
| Answers read through the new function, reports of the 13 Nov run rebuilt on copies | With no answer in the dataset (every answer from the run folder): identical to the reports built before the change, 79,070 cells and both HTML pages. With the run's 360 answers put into a copy of the dataset (every answer from the dataset, 347 of 347 questions): identical again |
| The self-test's own dataset and the real dataset | Not written to by the tests (compared by checksum) |
| `golden_workbook.py update` on copies | 11 edited fields: exactly 11 of 101,949 cells changed, formats, filters, drop-down lists, widths and heights unchanged. A new question, a new conversation and an added turn: rows added on the three sheets, the 310 count formulas of Personas, Coverage, Guardrails and Summary reach the new last row, the 190 Coverage shares divide by the new number of questions |
| `golden_workbook.py import` on copies | Edits made on 'Test Queries' and 'Conversation Scenarios' taken into the JSON; the questions kept their claim lists, which `claims.py status` then showed as out of date; an edit made only on 'Final golden' was named and not taken |
| The real workbook | Not written to: the same file as before the move (compared by checksum). `check` reports it in step with the JSON |

Not exercised: a run against the assistant and the judge with the JSON, and `claims.py build` with a real judge call.
Saving an answer at the moment the assistant replies was exercised by the self-test (a local stand-in for the
assistant) and by the offline tests, not against the assistant itself. No run was started.

## Files

| File | Change |
|---|---|
| `golden/golden_dataset.json` | New: the golden dataset |
| `golden/golden_test_cases_indexed_v2_20261105.claims.json` | Removed from `golden/`; its content is the `claim_list` of each question |
| `eval/golden_set.py` | Was `eval/workbook.py`. Reads and writes the JSON; hands each test case to the checks in the form they used before |
| `eval/golden_workbook.py` | New: `check`, `update`, `import` |
| `eval/claims.py` | Reads and writes the claim lists inside the JSON |
| `eval/collect.py` | Saves each answer in the golden dataset and in the run folder. `--import-workbook` (answers typed by testers; removed on 8 Dec 2026) read those two columns through `golden_workbook.py`; nothing else comes from the workbook |
| `eval/bot_answers.py` | New: saves an answer in both places; gives a run's answers to `run_eval.py`, `apply_overrides.py`, `facts_split.py`, `unanswered_split.py`, `findings_sheet.py`, `findings_page.py`, `summarize_run.py`, `checklist.py`; `status` and `take`. Since 4 Dec it reads a run's answers from `from_traces.jsonl` once its traces are imported |
| `eval/import_traces.py` | New (4 Dec): the reply as traced and `retrieve_context`, from the assistant's Langfuse traces |
| `eval/config.py`, `.env.example` | `GOLDEN_DATASET` (the JSON); `GOLDEN_WORKBOOK` now names the view; `GOLDEN_CLAIMS` is gone |
| `eval/selftest.py`, `eval/selftest_golden.json` | The self-test's six questions as a JSON file (was `selftest_workbook.xlsx`) |
| `eval/run_all.sh`, `eval/monitor_run.sh` | The opening check; the totals come from the JSON |

The workbook, the claims file, `workbook.py` and `claims.py` as they were before the move are in
`archive/golden-before-single-json-20261203/` on the QE's machine.

## To keep in mind

- Edit test cases in the JSON. An edit made in the workbook counts only after `golden_workbook.py import --apply`.
- The golden dataset now changes with every run, because the answers in it change. In git this shows as a large
  difference of that file after each run; the test cases themselves are unchanged unless `changes` says otherwise.
- Do not edit the JSON by hand while a run is asking the assistant: the editor would save over the answers written
  meanwhile. If that happens nothing is lost, the run folder has them: `bot_answers.py take RUN` puts them back.
- The scripts in `archive/golden-expansion/phase2/` that built the live set write to the workbook and to the earlier
  claims file. If they are ever run again, follow with `golden_workbook.py import --apply` and move the claim lists
  by hand; better, change the live test cases in the JSON.
- Removing a test case: delete it from the JSON and delete its rows from the workbook by hand.
- A new value of a category or persona does not get its own row on the workbook's Coverage or Personas sheet; those
  sheets count only the values they already list.
