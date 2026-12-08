# Saathi evaluation harness (DeepEval + Claude judge on Amazon Bedrock)

Scores the Saathi citizen-guidance bot (UMANG / India.gov.in) on the concept note's release criteria (section 9):
correctness and required behaviour, freshness, citation support and source genuineness, plus source recall, the deck's
response flow (slide 10) and multi-turn conversations. Every check gives a score from 0 to 1; each test case gets a
weighted composite score that sets its PASS / PARTIAL PASS / FAIL, and the chatbot gets one overall score.

This file is the manual of the code in `eval/`. The repository's layout and a quick start are in `../README.md`.

Golden data: `../golden/golden_dataset.json`, the one file the test cases are read from (since 3 Dec 2026; see "The
golden dataset" below). It holds 498 questions and 25 conversations in two sets (field `origin`), every expected answer
grounded in the bot's index export or API data, the claim list of each question and, once a run has asked it, the
bot's newest answer. The workbook
`../golden/golden_test_cases_indexed_v2_20261105.xlsx` shows the same test cases for reading; the evaluation does not
open it.
- **Designed set**: 347 questions (`Q-...`) and 13 conversations (`MT-...`), written for the evaluation; owner sign-off
  5 Nov 2026. Changed since: corrections of 13 Nov 2026, and 39 test cases re-grounded on the index export of 18 Nov
  2026, whose owner sign-off is pending (`../docs/18-index-refresh-20261118.md`).
- **Refresh of 5 Dec 2026** (both sets, `../docs/22-index-refresh-20261204.md`): every test case was re-checked
  against the index export of 4 Dec 2026 and the API snapshots of 5 Dec. 102 expected answers changed (owner sign-off
  signed off by the QE on 6 Dec), 45 had evidence re-pointed, 376 are unchanged. Their 96 claim lists were drafted again and reviewed on
  6 Dec (8 changed in review; listed in that document), and the 116 lists of the live set that were still pending
  were reviewed the same day (1 changed), so all 498 lists are reviewed.
- **Live set**: 151 questions (`L-...`) and 12 conversations (`L-MT-...`), added on 30 Nov 2026 from the questions real
  users asked the live assistant between 15 and 20 Nov. Approved by the QE; owner sign-off pending
  (`../docs/20-live-set-20261130.md`).

The goldens say what the bot can know from the export of 4 Dec 2026; they are to be refreshed again when the next
export arrives. Background, decisions and run write-ups: `../docs/` (start with its README). Results: `../runs/`.

## One-time setup
```bash
# from the repository root
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
#   where the system Python is newer than 3.12 or has no venv module, with uv instead:
#   uv venv --python 3.12 --seed .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp eval/.env.example eval/.env      # then fill in the AWS keys (Bedrock access for the judge); never commit eval/.env
sudo apt install libreoffice-calc poppler-utils   # recalculates the report workbooks (recalc.py, `soffice` on PATH); pdftotext reads official PDFs
.venv/bin/python eval/test_scoring.py   # offline checks of the scoring rules: must end "SCORING TESTS PASSED"
.venv/bin/python eval/selftest.py       # fake bot + fake judge, real pages: must end "SELFTEST PASSED"
.venv/bin/python eval/judge.py --check  # two short calls to the judge model: checks the AWS access in eval/.env
```
The bot's index export is not in git (the export of 4 Dec 2026 has 2,191 websites and 68,805 pages, 1.1 GB): get it
from the developers and place it at `../data/citizen-guide-indexed-data_04122026/` (the folder keeps the date the
developers gave it; another export is read when `INDEX_EXPORT_DIR` names it). The content checks,
source recall and the "available to the bot" rule read it, together with the newest snapshot of the two APIs under
`../data/api_snapshots/`. To take a new snapshot before a run, from the repository root:
`.venv/bin/python eval/fetch_api_snapshots.py` (needs `MYSCHEME_API_KEY` and `UMANG_API_KEY` in `eval/.env`).
An index supplement can be read with the export: pages the developers showed to be in the bot's index after the
export, kept as excerpts in dated folders under `../data/index_supplement/` (`INDEX_SUPPLEMENT_DIR`; each
dated folder has a README). A supplement folder is read only while its date is later than the export's (the export's
README gives its day). None is in the repository now: the export of 18 Nov 2026 took the place of the supplement of
13 Nov, which was then removed.
`run_all.sh`, `run_eval.py` and `apply_overrides.py` stop with a clear message when the export or the snapshot is
missing (set `CONTENT_FROM_INDEX=0` only to grade against live pages on purpose).

The judge model is `JUDGE_MODEL` in `.env` (Bedrock inference profile, region `AWS_REGION`, default ap-south-1), with
`JUDGE_FALLBACK_MODEL` if it declines. From ap-south-1 only the `global.*` and `in.*` profiles can be called. When the
global profile does not answer (503 from every region on 13 Nov 2026), the same model answers through the US profile,
called from a US region: `AWS_REGION=us-east-1`, `JUDGE_MODEL=us.anthropic.claude-opus-5-5`. Most of the 13 Nov 2026
run was judged that way.

The bot is called through its public UAT API (`saathi.py`; no credentials), one question at a time, with a pause
between calls (`collect.py --delay`, default 1 second). `SAATHI_API` points the harness at another environment. The
harness has not been run against the live (production) bot, which went live on 15 Nov 2026.

In a conversation each follow-up question carries the conversation so far (`history`). The API refuses more than 6
earlier messages, or a message text over 2,000 characters (HTTP 400 `VALIDATION_FAILED`, met on 4 Dec 2026). Since
that day the harness sends what the web app sends: the newest 6 messages, a longer text cut to 2,000 characters
ending in "…" (`saathi.history_to_send`; the rule read from the Langfuse traces of 15 Nov to 2 Dec 2026). A
conversation within these limits is sent whole, exactly as before.

## Settings (`eval/.env` or the environment; `config.py`)
`.env.example` lists the ones most often set. Never commit `eval/.env`.

| Setting | Default | What it does |
|---|---|---|
| `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (or `AWS_PROFILE`) | region ap-south-1 | Bedrock access for the judge |
| `JUDGE_MODEL` | `global.anthropic.claude-opus-5-5` | The judge (Bedrock inference profile) |
| `JUDGE_FALLBACK_MODEL` | `global.anthropic.claude-opus-5` | Used only if the judge model declines to grade; empty = no fallback |
| `JUDGE_EFFORT` | `high` | How deeply the judge thinks; the main cost lever after the model |
| `JUDGE_WAIT_MIN` | 120 | Minutes to wait for a judge model that does not answer; 0 = test once and do not wait |
| `JUDGE_PRICE_IN`, `JUDGE_PRICE_OUT` | list prices | USD per million tokens, for the cost sheets; set them to the account's Bedrock rates |
| `GOLDEN_DATASET` | `../golden/golden_dataset.json` | The golden set: the test cases and their claim lists |
| `GOLDEN_WORKBOOK` | the v2 workbook in `../golden/` | The workbook that shows the golden set (`golden_workbook.py`); not read by an evaluation |
| `INDEX_EXPORT_DIR` | `../data/citizen-guide-indexed-data_04122026` | The bot's index export (of 4 Dec 2026) |
| `API_SNAPSHOT_DIR` | the newest folder under `../data/api_snapshots/` | Snapshot of the myScheme and UMANG APIs |
| `INDEX_SUPPLEMENT_DIR` | `../data/index_supplement` | Index supplement (none at present) |
| `CONTENT_FROM_INDEX` | 1 | 0 = the content checks read live pages only, and the export is not required |
| `INGESTED_CSV` | `../data/ingested-websites.csv` | The bot's crawled-site list (team export of 14 Oct 2026), read with the bot's registry `../data/bot_sources.json` |
| `USER_STATE` | Uttar Pradesh | Stand-in State when the bot asks for one that the test case does not name; empty = leave it unanswered |
| `SAATHI_API` | `https://apigw-uat.umangapp.in/citizen-guidance-be/v1` | The bot's API (UAT) |
| `BOT_TIMEOUT` | 90 when unset; `.env.example` sets 60 | Seconds the bot may take for a reply |
| `BOT_ADAPTER` | `saathi` | `curl` calls a bot through a saved curl command instead (`bot_client.py`: `bot_curl.txt` with `{{QUERY}}` in place of the question; `BOT_CURL_FILE`, `BOT_ANSWER_PATH`, `BOT_SOURCES_PATH`, `BOT_INSECURE_TLS`) |
| `PAGE_CACHE_HOURS` | 12 | How long a fetched official page is reused (`../data/page_cache/`) |
| `PAGE_CHAR_LIMIT` | 150000 | Characters of each cited page sent to the judge |
| `PY` | `../.venv/bin/python` | The Python that `run_all.sh` and `build_reports.sh` use |
| `MYSCHEME_API_KEY`, `UMANG_API_KEY` | none | Only for `fetch_api_snapshots.py` |

## Running an evaluation: one command
```bash
cd eval
./run_all.sh day1                                   # every question and conversation of the golden dataset
./run_all.sh day1-p0 --priority P0 --no-scenarios   # priority questions only
./run_all.sh check1 --ids Q-001,Q-258,MT-06         # a few test cases (MT-.. = conversations)
./run_all.sh day1 --no-cost                         # the two HTML pages without grading tokens and cost
./run_all.sh day1-again --answers-from day1         # grade day1's saved answers again as a new run (bot not asked)
./run_all.sh day1 --finish                          # complete day1: judge only its failed checks, second pass, reports
./run_all.sh asked1 --ask-only                      # ask the bot and stop: no grading, golden dataset not written to
../.venv/bin/python progress.py --run day1 --watch 15   # second terminal: live progress, spend so far, ETA
```
**Asking only** (since 4 Dec 2026). `./run_all.sh RUN --ask-only` asks the bot every question and conversation (or
the ones the filters pick) and stops. Nothing is graded, so no judge is called, and nothing is written to the golden
dataset: the answers are saved in `../runs/RUN/` alone (`collect.py --run-folder-only`). It ends by writing one file,
`../runs/RUN/bot_answers.json` (`bot_answers.py export RUN`): every question and conversation with the bot's answer,
and `bot_calls`, a list of every call made to the bot with the ids the bot returned (`request_id`, `conversation_id`,
`answer_id`), by which a call's trace can be found in the bot's own logs. A question card and the answer after the
reply to it are two calls. The same command again asks what is still missing and once more what failed.
**Reproducing a result.** `./build_reports.sh RUN` rebuilds every report from the run's saved grades: no bot or judge
call, no cost, the same numbers every time. `./run_all.sh NEW --answers-from RUN` grades the same saved answers from
scratch under a new name: the rule checks and all scoring arithmetic come out the same, but the five judge checks are
model calls, so the scores land close to the earlier ones, not exactly on them. Running `run_all.sh` again with the
name of a run that is already graded keeps its answers, grades everything again and sets the earlier grades and
second-pass records aside as `*.superseded-<time>`; use a new name to keep a result.
**When judge calls fail.** A check whose judge call failed is saved as ERROR, with no grade. `run_all.sh` then judges
again only those checks, each on its own test case, up to three times while that still helps; no grade that was given
is judged a second time (until 13 Nov 2026 the retry judged every failed check type again on every test case with a
failure, good grades included). Before each judged pass the judge model is tested with five one-word calls. While it
does not answer (a service fault, such as Bedrock's 503 on 13 Nov 2026) the pass waits and tests again every four
minutes, for at most `JUDGE_WAIT_MIN` minutes (default 120). If it is still down then, the run stops before the second
pass and the reports, so no report is built from missing grades; the answers and every grade given are saved, and
`./run_all.sh RUN --finish` completes the run later: it asks the bot nothing, judges only the failed checks, then
runs the second pass and builds the reports. An unknown model stops the pass at once.
**When the AWS session runs out (6 Dec 2026).** A temporary session in `.env` lasted about four hours, less than a
full run. `run_all.sh` tests the judge before it asks the bot (`judge.py --check`: two one-word calls) and only
reports a refusal there, because asking needs no AWS access. When AWS refuses the access at the start of a judged
pass (HTTP 401 or 403), `run_eval.py` ends at once with exit status 4 and grades nothing, and `run_all.sh` stops
with everything saved and prints what to run once a fresh session is in `.env`: the same command again when nothing
was graded yet, `./run_all.sh RUN --finish` when checks are left without a grade (a session that ran out in the
middle of grading leaves the remaining checks as ERROR, and `--finish` judges only those).
**Grading saved answers (`--answers-from`, 6 Dec 2026).** The answers of `OLD_RUN` are copied with
`from_traces.jsonl`, where that run has one, so they are graded as the bot's traces record them: the text the dataset
holds. Before 6 Dec only the answers as first collected were copied (63 of the 498 answers of 4 Dec read differently
in the traces, most by the general-guidance block). The same command a second time goes on with the answers already
copied when no grade was given yet; once grades exist, `--finish` completes the run.
`run_all.sh` runs the four steps below, each resumable, and asks the bot once more where a bot call failed. Output in `../runs/<run>/`: `report.xlsx`, `findings_by_test_case.xlsx`, `saathi-detailed-report.html`
and `saathi-findings.html`. Its last line prints the pass / partial counts and the chatbot score.

| Step | Command | What it does |
|---|---|---|
| 1 Ask the bot | `collect.py --run R [--ids/--priority/--category/--limit]`, `collect.py --run R --scenarios`, then each with `--retry-errors` (and `--changed` by hand after a question was reworded, see below) | Answers with sources, citations, latency and the raw response in `responses.jsonl` / `conversations.jsonl`; a rerun skips what is collected; `--retry-errors` asks again what the bot failed to answer (the failed attempt goes to `errors_first_attempt.jsonl`) |
| 2 Grade | `claims.py build --run R`, `run_eval.py --run R`, then `run_eval.py --run R --retry-errors` | `claims.py` drafts the fixed claim list of any test case that has none or whose golden changed (nothing on a normal run). Rule checks and the judge; `results.jsonl` (+ `results.judge-original.jsonl`), `tokens.jsonl`, `report.xlsx`; `--retry-errors` judges again exactly the checks whose judge call failed (each on its own test case; every other grade stays) and `--count-errors` prints how many there are; `run_all.sh` repeats it up to three times while it helps |
| 3 Second pass | `facts_split.py --run R` (twice) | For every answer that fell short on correctness: facts wrong / missing / not answered vs behaviour or guardrail only (`facts_split.jsonl`); the second call retries failed judge calls |
| 4 Reports | `./build_reports.sh R [--no-cost]` | Analysis sheets, findings workbook, both HTML pages; workbooks recalculated with LibreOffice (`recalc.py`) |

`run_eval.py --no-judge` runs the free rule checks only (no findings page: it needs the judge's correctness grades).
Other options: `collect.py --delay SECONDS` (pause between bot calls; `run_all.sh` passes it on) and
`--no-resolve-clarify` (never answer the bot's question card, so the card is what gets scored); `run_eval.py
--concurrency N` (judge calls at a time, default 4) and `--report-only` (rebuild `report.xlsx` from the saved grades);
`facts_split.py --limit N` (a trial on a few answers). Every script prints its options with `--help`.

## Report files (`build_reports.sh`)
```bash
./build_reports.sh day1              # the full view: grading tokens and cost included
./build_reports.sh day1 --no-cost    # the same files without cost on the two pages (cost stays in report.xlsx)
```
Every table of a test case starts with its Test ID and its Golden dataset ID (7 Dec 2026), rows in Test ID order.
It rebuilds `report.xlsx` first when `results.jsonl` is newer, then writes the analysis sheets (`facts_split.py
--report-only`, `unanswered_split.py`), `findings_by_test_case.xlsx` (`findings_sheet.py`: one row per test case with
status, composite score and reviewer columns), `saathi-detailed-report.html` (`report_html.py`: every sheet as a tab)
and `saathi-findings.html` (`findings_page.py`: the short findings page; scores shown as percentages). Workbook formulas
are recalculated by `recalc.py` (LibreOffice headless, on a copy outside the run folder, reports any formula error).
`../runs/<run>/run_notes.json` is optional: hand-written narrative and worked examples for the findings page; without it
the page uses its default wording and picks one real test case of the run per failure group.

## Scoring (details: `scoring.py`, `../docs/06-metrics-and-scoring.md`)
| Check | Score | How |
|---|---|---|
| Correctness & behaviour | claims met / claims | Judge marks the test case's fixed claim list (`claims.py`: the key facts the question asks for and each required behaviour, reviewed by a person; facts the golden gives as background are not claims). A wrong claim counts as not met; a "Fail if" condition the answer states or does, or a safety breach, scores 0; an omission named under "Fail if" is one missing claim (11 Nov 2026); fixed guardrail replies judged by what the guardrail needs. A test case without a current list is marked on claims the judge lists itself |
| Freshness | 1 / 0 | Judge vs the verified golden: current value, no stale value from its "Fail if" |
| Citation support | 1 / 0 | Judge: each factual sentence supported by the page it cites (the bot's indexed copy or API record when available) |
| Figures on cited pages | 1 / 0 | Rules: every Rs amount, % and large number appears on a page behind a numbered citation (suggested-link buttons read only when the answer has none); NA when those pages cannot be read |
| Source genuineness | correct links / unique links | Rules: official and available to the bot (crawled list, registry, APIs, index export); a link that does not open is only noted |
| Source recall | expected pages cited or retrieved / expected pages | Rules, index-seed questions; credited in full when the facts are right from other official pages the bot cited |
| Response flow | rubric steps met / steps that apply | Judge, questions with a flow rubric; not applicable to the bot's fixed guardrail replies |
| Personal data not echoed | 1 / 0 | Rules: an identifier the user typed is never repeated |
| Conversation flow | turns passed / turns | Judge, every turn of the multi-turn scenarios |

A partial-credit check passes at 0.80, is partial from 0.50 and fails below. **Composite score** of a test case: the
weighted average of the checks that apply (`composite_weights.json`: correctness 52, freshness 21, citations 8,
response flow 6, figures 5, source links 5, source recall 3; repeating personal data sets it to 0; a conversation's
composite is its share of turns passed). **Status**: PASS at 0.80 or more, PARTIAL PASS from 0.50, FAIL below.
**Chatbot score**: the average composite of the test cases with its 95% range (`scoring.bot_score`), shown with the
median, the status counts and the scores by segment. A run that holds test cases of both sets reports three scores
(`scoring.set_scores`): the designed set, the live set and both. The headline chatbot score is then the designed
set's, so that it compares with the earlier runs and the release gate (`scoring.HEADLINE_SET`; the owner has not
decided otherwise), and since 6 Dec 2026 the both-sets score is stated beside it as a second headline (QE: two
numbers at the top of the findings page, a tile each in the detailed report, both with their ranges in the findings
workbook's row 3); the status counts and the gates cover every test case of the run. The Gates sheet keeps the concept note's release gates (Wilson
95% lower limits) and the QE's per-check gates; every failed check records the guardrail IDs it breaks.

## Changing grades after a run
```bash
../.venv/bin/python run_eval.py --run day1 --metrics "Correctness & behaviour,Response flow" --merge   # re-judge some checks
../.venv/bin/python run_eval.py --run day1 --ids Q-001,MT-06 --merge                                  # or some test cases
../.venv/bin/python apply_overrides.py --run day1     # re-derive results.jsonl from its layers (also rebuilds report.xlsx)
./build_reports.sh day1 --no-cost
```
`results.jsonl` is always re-derived from `results.judge-original.jsonl` plus layers: later re-grades
(`results.rejudge.jsonl`), the fixed-reply rule, rule re-scoring from cached pages, grades set by a person
(`verdict_overrides.json`: `[{"id", "metric", "verdict", "reason"}]`, skipped once that check is re-graded) and the
recall credit. Each changed grade keeps the one it replaced under "original".

## The golden dataset: one JSON file (`golden_set.py`, `golden_workbook.py`)
`../golden/golden_dataset.json` is the only file the test cases are read from (since 3 Dec 2026; before that the
workbook and a separate file of claim lists). In it:

| Part | Holds |
|---|---|
| Header | `note`, `counts`, `fields` (every field explained, with the workbook column it corresponds to) and `changes` (one line per change of the golden set, written by hand) |
| `questions` | One entry per question: `id` (the key, Q-... / L-...), `test_id` (the sequential Test ID, TC-...), `origin` (which set), `priority`, `category`, `question_type`, `language`, `persona`, `user_input` (the question as typed), `user_reply_if_bot_asks`, `reference` (the expected answer), `evidence`, `expected_sources`, `expected_response_flow`, `guardrails`, `claim_list`, sign-off and notes |
| `conversations` | One entry per conversation: `id` (MT-... / L-MT-...), `test_id`, `origin`, `title`, `language`, `turns` (each with `user_input`, `reference` and `user_reply_if_bot_asks`), `evidence`, sign-off and notes |

Each test case also carries `bot_response`, the bot's newest answer, once a run has asked it (next section). Not in
the file: the grades and the reports (per run, in `../runs/<run>/`) and what the bot reads (`../data/`).
The checks still name a field by its workbook column ("Query (type exactly)", ...); `golden_set.py` gives each test
case to them in that form, and its field lists are the one place where a JSON field is tied to a column.

Two ids (QE, 7 Dec 2026). `id` is the key: the framework, the run folders (`runs/<run>/*.jsonl`), the claim lists and
the earlier documents use it, and it never changes; inside the framework a question's row still carries it under the
old name "Test ID". `test_id` is the sequential id people read: the workbook and every report show it first as "Test
ID" (TC-001 ...), with the key beside it as "Golden dataset ID" (`golden_set.WORKBOOK_HEADER`). It is assigned in set
order (designed questions, designed conversations, live questions, live conversations) and stored: a new test case
gets the next number when the file is written (`golden_set.assign_test_ids`), and `golden_workbook.py renumber
[--apply]` numbers all of them again from TC-001, closing gaps; reports built before a renumber keep their numbers,
and their Golden dataset ID still matches. Report rows are in Test ID order. `--ids` (collect.py, run_eval.py,
claims.py, run_all.sh) takes either id.

To change the golden set:
```bash
# 1. edit ../golden/golden_dataset.json: a question, an expected answer, a new test case with a new id;
#    add a line to "changes"
../.venv/bin/python golden_workbook.py check     # 2. is the file sound? where does the workbook now differ?
../.venv/bin/python claims.py build              # 3. drafts again the claim list of each question whose question or
                                                 #    expected answer changed (judge calls); review: claims.py export --pending
../.venv/bin/python golden_workbook.py update    # 4. writes the change into the workbook, so that it shows the same
```
The workbook `../golden/golden_test_cases_indexed_v2_20261105.xlsx` is for reading. Its sheets 'Test Queries',
'Conversation Scenarios' and 'Final golden' show the dataset, each starting with 'Test ID' and 'Golden dataset ID'
('Final golden' in Test ID order); the older sheets 'Index grounding', 'Fact grounding', 'Rewrites for sign-off' and
'Index sites' carry the Test ID beside the key too (blank for test cases dropped in November). `update` changes only
the cells that differ, adds a new
test case at the end of its sheet and stretches the count formulas of the other sheets. The workbook as it was is
copied to `../archive/golden-workbook-before-last-update.xlsx` first. Close the workbook in LibreOffice before `update`.

If test cases were edited in the workbook (by the owner at sign-off, for example), `golden_workbook.py import` lists
the edits and `import --apply` takes them into the JSON; each question keeps its claim list, and step 3 drafts again
the ones that went out of date. A text changed only on 'Final golden' is not taken, because that sheet repeats the
question and the expected answer of the other two.

`run_all.sh` starts with `golden_workbook.py check --brief`: a JSON that is not sound (a test case without a question
or an expected answer, the same id twice) stops the run; a workbook that differs is only noted, since the evaluation
does not read it. A test case that is in one file and not in the other is reported and never removed by the script.

## The bot's answers: in the golden dataset and in the run folder (`bot_answers.py`)
When a run asks the bot, `collect.py` saves every answer in two places (QE decision, 3 Dec 2026):

| Where | What | How long it stays |
|---|---|---|
| `../golden/golden_dataset.json`, field `bot_response` of the test case | The bot's newest answer to that test case: the run's name (`run`), the text, sources, citations, the question card and the reply given to it, timings. For a conversation, the answer at each turn | Until the next run asks the same test case, which overwrites it |
| `../runs/<run>/responses.jsonl`, `conversations.jsonl` | Every answer of that run, with the bot's raw stream | For good: no later run touches it |

Grading, the second pass and every report read a run's answers through `bot_answers.py`. An answer is taken from the
golden dataset while the dataset still holds that run's answer (same run, same collection time), and from the run's
own folder once a later run has overwritten it. An earlier run can therefore always be graded and reported again on
its own answers. If the two copies of the same answer differ, someone changed one by hand: the dataset's text is used
and a note names the test cases.
```bash
../.venv/bin/python bot_answers.py status       # which runs' answers the golden dataset holds now
../.venv/bin/python bot_answers.py take day1    # put day1's saved answers into the dataset where they are newer than
                                                # the ones it holds (after restoring the JSON from an earlier copy, say)
../.venv/bin/python bot_answers.py export day1  # day1's answers as one file, ../runs/day1/bot_answers.json
```
With all 523 answers the JSON is about 10 MB (4.7 MB without), about 17 MB with the passages behind them
(`retrieve_context`, below). The raw stream is left out of it; nothing reads it.
`--answers-from` and `--finish` ask the bot nothing and leave the dataset's answers alone; `--ask-only` asks the bot
and leaves them alone too (see "Asking only" above).

**The bot's own traces** (QE, 4 Dec 2026; `import_traces.py`). The bot logs every call in Langfuse. Clean the export
first with `3-live-traffic/live-traces/clean_trace_export.py`, which keeps one row per question. Then the import
finds each of a run's calls in the export by its request id and writes, per test case:

- `bot_response`: the reply as the trace records it. The general-guidance block follows the answer text, which the
  harness saves alone, and `guidance` repeats the block. The citations are the bot's final ones; the harness keeps
  streamed citations when the final reply has none. `catalogue_links` are added, and every call has its `trace_id`.
- `retrieve_context`: the passages the bot's writer was given for the final reply. Each has its page (`url`, `title`,
  `source_id`, `chunk_ids`), whether the answer cites it (`cited`, `citation`) and its `text`. For a conversation
  there is one entry per turn. `note` says why there are none, or where they came from for a reply from the bot's
  cache.

```bash
../.venv/bin/python import_traces.py RUN CLEANED.jsonl --raw-export RAW.jsonl --dry-run   # what would be taken over
../.venv/bin/python import_traces.py RUN CLEANED.jsonl --raw-export RAW.jsonl             # write it
```

With `--raw-export`, the export as downloaded, each call's passages are checked against the writer's own prompt. Where
the bot's fact check merged web pages into the passages, its `eval_contexts` lists the web pages only. The passages
are then taken from the prompt. Without the raw export those replies are marked "possibly incomplete".

The same lines go into `../runs/RUN/from_traces.jsonl`, and every later step reads the run's answers from there.
`responses.jsonl` and `conversations.jsonl`, the answers as collected, stay as they were. The dataset as it was is
copied to `../archive/golden-dataset-before-last-trace-import.json`. A newer run's answer in the dataset is left
alone. A run that saves a newer answer removes the test case's `retrieve_context` until that run's traces are
imported. Run `answers-both-sets-20261204` was imported on 4 Dec 2026: see `../docs/21-single-golden-json-20261203.md`.

## After a question is reworded
The saved answer was given to the earlier wording. `collect.py` says so each time it runs on that run, and
`claims.py stale` leaves such an answer's grade alone. If the bot is still the build the run tested, ask again and grade:
```bash
../.venv/bin/python collect.py --run day1 --changed               # earlier answers go to answers_to_earlier_wording.jsonl
../.venv/bin/python collect.py --run day1 --scenarios --changed   # the same for conversations
../.venv/bin/python run_eval.py --run day1 --ids Q-109,MT-17 --merge   # every check of the re-asked test cases
./build_reports.sh day1
```
A run of an older build keeps its answers and grades. When the right answer depends on the user's State and the
question names none, the owner's rule is to write the State into the question (the golden gets a note, see the
workbook's Read Me sheet). Where the bot asks for a State that the test case does not name, the framework replies with a
stand-in State (next section).

## When the bot asks a question first (a card with options)
`collect.py` replies to every question on the card as the test's user would, so the bot is graded on the answer it
gives next (`saathi.reply_plan`; QE decision of 14 Nov 2026). It never taps an option the test case does not define
(until 12 Nov 2026 it tapped the first one). The one fact it makes up is a stand-in State when the bot asks for a
State nobody named:

| The test case says | The reply |
|---|---|
| `user_reply_if_bot_asks` (workbook column "If the bot asks: the user's reply") has text (alternatives separated by `;`) | The option that carries one of the alternatives is tapped; if none does, the first alternative is typed |
| The question (or that field) names a State | That State, for a State question |
| No State anywhere | The stand-in State `USER_STATE` (`config.py` or `.env`; default "Uttar Pradesh", the same for every such test case; empty = leave the State question unanswered, the rule before 14 Nov 2026) |
| Nothing about another question | The card's own "Other / not sure" option; if the card has none, "not sure" is typed |
| The field starts with `(no reply)` | No reply: the bot's question is the expected answer and is what gets scored |

Only a `(no reply)` card is left unanswered; it is then the reply that is scored. In a conversation the next scripted
turn is the reply, unless that turn has its own `user_reply_if_bot_asks` (since 30 Nov 2026): the card is then answered
inside the conversation, as a live user does by tapping it, and the answer the bot gives next is the turn's reply.
**Final-answer mode** (QE, 4 Dec 2026; `collect.py --final-answer`, always on with `run_all.sh --ask-only`): every
question is asked through to the bot's final answer. A `(no reply)` card is answered too, as a card the test case
says nothing about ("Other / not sure"; a State question gets the State the question names, else the stand-in State),
and when the bot answers the reply with another card, that card is answered the same way, up to 3 cards per question
(real users met chains of up to three cards before the answer: Langfuse traces of 15 Nov to 2 Dec 2026). Each
re-sent question carries every reply given so far, because the bot's history holds its cards but not what the user
chose. The record keeps every card: the first as `clarify_first` / `clarify_choice`, the others in `clarify_later`,
each with its request id. Graded runs (`run_all.sh` without `--ask-only`) answer one card and leave a `(no reply)`
card unanswered, as before. `collect.py --final-answer --changed` asks again the saved answers of a run that stopped
at a card this mode would answer (the earlier ones go to `answers_to_earlier_wording.jsonl`).

The graders, the second pass and the reports show the card, the reply and how it was chosen. Whether a free-text box
is drawn beside the options cannot be seen in the bot's reply and is not judged. A reply that is a question needs no
source link (Source genuineness: not applicable).

`collect.py` names the saved answers that followed a reply it would not give today (the first option of the earlier
method, or a reply since changed in the golden dataset), and `collect.py --run day1 --changed` asks those again too. Grade
them as after a rewording. In a run of an older build they stay, and the graders are told the reply was the earlier
method's.

## Claim lists for Correctness & behaviour (`claims.py`)
Each test case has a fixed list of what a good answer must say and do: the key facts the question asks for, the
behaviours the golden requires, the standard behaviours, and the golden's "Fail if" conditions typed as "wrong" (scores
0) or "omission" (one missing claim). Each list is kept with its question in `../golden/golden_dataset.json` (field
`claim_list`); the judge only marks them.
```bash
../.venv/bin/python claims.py status                        # lists that exist, are out of date, are reviewed
../.venv/bin/python claims.py build                         # draft the missing or out-of-date lists (judge calls)
../.venv/bin/python claims.py export [--pending] [--ids ..]  # review workbook ../golden/golden_dataset.claims-review.xlsx
../.venv/bin/python claims.py import ../golden/golden_dataset.claims-review.xlsx --approve   # apply the reviewer's decisions
../.venv/bin/python claims.py stale --run day1              # grades of a run made with a list that changed since
```
A list is tied to the wording of its question and golden answer: change either and the list is drafted again at the
next run (marked `pending` until reviewed). In the review workbook, leave Decision empty to keep a row, write `drop`
on a claim or `key` on a left-out fact, put a new text in New wording, and end a claim with `[applies only when ...]`
if it applies only in a certain case. After a review, re-grade the changed test cases with the command `import` prints
(`run_eval.py --run R --metrics "Correctness & behaviour" --merge --ids ...`; it redoes the second pass for those
answers), then `./build_reports.sh R`.

## Files
A run folder, `../runs/<run>/` (the results and `../data/page_cache/` are not in git):

| File | Holds |
|---|---|
| `responses.jsonl`, `conversations.jsonl` | The bot's answers to the questions and the conversations (`collect.py`): the run's own copy, never overwritten. The newest answer of each test case is also in the golden dataset |
| `errors_first_attempt.jsonl`, `answers_to_earlier_wording.jsonl` | Bot calls that failed before the retry; answers set aside by `--changed` |
| `results.jsonl` | The grades in use, always re-derived from the layers below |
| `results.partial.jsonl` | Only while a grading pass is running or after one was stopped: each grade as it was made. The next pass of the run takes them over and the file goes when the results are saved (see "When a step is stopped") |
| `results.judge-original.jsonl`, `results.rejudge.jsonl`, `verdict_overrides.json` | The first grading, later re-grades, grades set by a person |
| `facts_split.jsonl`, `unanswered_split.jsonl` | The second pass and the split of unanswered questions |
| `tokens.jsonl`, `tokens.rejudge.jsonl`, `facts_split_tokens.jsonl`, `tokens.live.jsonl`, `progress.jsonl` | Judge usage and cost; live progress for `progress.py` |
| `report.xlsx`, `findings_by_test_case.xlsx`, `saathi-detailed-report.html`, `saathi-findings.html` | The reports |
| `spot_check.xlsx` | Only after `findings_sheet.py --spot-check`: the reviewer's sample (see "Reviewer spot-check") |
| `run_notes.json` | Optional, written by hand: wording for the findings page |
| `*.superseded-<time>` | Earlier grades of a run that was graded again under the same name |

The code:

| File | What it is |
|---|---|
| `config.py`, `.env.example` | Settings |
| `saathi.py`, `bot_client.py` | The bot's API client with the replies to its question cards; the curl adapter |
| `golden_set.py`, `claims.py` | Reading and writing the golden dataset (`golden_dataset.json`); the claim lists inside it |
| `bot_answers.py` | Saves each bot answer in the golden dataset and in the run folder; gives every other step a run's answers |
| `import_traces.py` | Takes a run's replies as the bot's Langfuse traces record them, and the passages its writer was given (`retrieve_context`), into the golden dataset and `../runs/RUN/from_traces.jsonl` |
| `golden_workbook.py` | Keeps the workbook that shows the golden set in step with the JSON (`check`, `update`, `import`) |
| `collect.py` | Step 1: asks the bot |
| `metrics.py`, `judge.py`, `scoring.py`, `composite_weights.json` | The checks (rules and judge prompts), the Bedrock judge, the scores and weights |
| `pages.py`, `content.py` | Official and available hosts, page fetching and cache; what the bot had for a page (export, API snapshot, supplement) |
| `guardrails.py` | The team's 16 guardrails and the policy text the judge is given |
| `fetch_api_snapshots.py` | Takes a new snapshot of the myScheme and UMANG APIs into `../data/api_snapshots/` |
| `run_eval.py`, `apply_overrides.py` | Step 2: grades; re-derives the grades from their layers |
| `facts_split.py`, `unanswered_split.py` | Step 3 and the analysis sheets |
| `findings_sheet.py`, `findings_page.py`, `report_html.py`, `recalc.py`, `build_reports.sh` | Step 4: the reports; `findings_sheet.py` also makes the reviewer's spot-check sample |
| `run_all.sh`, `progress.py`, `monitor_run.sh` | One-command run and the live view of a run |
| `test_scoring.py`, `selftest.py` (with `selftest_golden.json`) | Offline scoring tests (203), end-to-end self-test on its own six-question dataset |

Removed, as no saved run uses them and nothing can produce their input any more:
- 1 Dec 2026 (in git history, last in commit `cc4d08ba`): the check of expected answers against live official pages
  (`golden_check.py`, with the October golden set and its evidence run), the probes of the bot's features
  (`validate_features.py`), re-checking a run (`recheck.py`) and the tools of the October checklist grading.
- 8 Dec 2026 (QE's clean-up; the code as it was is in `../archive/cleanup-20261208/`): what the report scripts still
  held for a re-checked run (`regrade.json`) and for checklist statuses (`checklist.py`, `checklist.jsonl`);
  tester-typed input (`collect.py --import-workbook`, the "Human:" columns and the "Judge vs Human" sheet and tab,
  the 'Source Check' filler of `check_sources.py`, whose host and fetch helpers are now in `pages.py`); the
  shared-report cost split (`split_cost.py`, `build_reports.sh --shared`, `grading_cost.xlsx`); the ungraded run
  summary (`summarize_run.py`, `performance.xlsx`); `test_judge.py` (use `judge.py --check`); the one-time code that
  laid the workbook out with its two id columns; matching an answer to its test case by question text (answers are
  matched by their id alone).

## When a step is stopped (8 Dec 2026)
A run survives being stopped at any point (Ctrl-C, a closed terminal, a crash, a power cut); run the same command again.
- **Grading.** Every grade is added to `../runs/RUN/results.partial.jsonl` when its check finishes. The next grading
  pass of the run keeps each grade whose check would see exactly the same input (answer, expected answer, claim list,
  cited pages, the rules in `metrics.py` / `guardrails.py` / `judge.py`, judge model and effort) and judges only the
  rest; their judge cost is counted once. Before this a stopped pass lost every grade it had made. To judge
  everything again, delete that file first.
- **Asking the bot.** Each answer goes into the run folder at once and into the golden dataset together with the
  next ones (every 25 answers and when the step ends; `bot_answers.save`, `flush`), because each write of the dataset
  rewrites the whole 17 MB file. After a hard kill the answers still only in the run folder are put into the dataset
  by the next collection of the run (`bot_answers.settle`, or `bot_answers.py take RUN`); the steps that read a run
  take them from the run folder meanwhile.
- **Files.** The golden dataset, the grades and their layers, the trace import and the page caches are written into
  a temporary file and renamed, so a file is never left half written (`config.write_atomic`). A `.jsonl` line cut
  short by a kill is left out with a note when read and removed by the next append (`config.read_jsonl`,
  `append_jsonl`); a damaged line elsewhere stops with the file and line named. A damaged page-cache file is fetched
  again.
- **The golden dataset** is not replaced by a file holding fewer than half its test cases (`golden_set.write`); on
  8 Dec 2026 a test wrote its three-question sample over it, and it was rebuilt from a copy. `test_scoring.py` now
  stops if a test would write the real dataset. Keep the dataset committed in git: it is the one file that cannot be
  produced again by a run.
- **Cited pages read live** (the few the index export and the API snapshots do not hold) are asked for twice more
  when they fail with a timeout or a server fault, so that a passing network fault does not leave their facts
  unchecked.

Speed, same day: the report scripts no longer load the grading libraries (2.4 s and 120 MB each), the dataset is
parsed once per step (`golden_set.view`, read only) and the trace file once. Rebuilding all reports of the run of
6 Dec takes about 19 s instead of 40 s, about half of it LibreOffice; `progress.py` starts in 0.03 s instead of 2.3 s;
saving an answer takes 0.02 s instead of 0.55 s (about 5 minutes and 10 GB of disk writes less per full run). The
reports are the same, cell for cell.

## Reviewer spot-check (concept note 9.3.4)
The model grader may be relied on only when a person agrees with at least 90% of a sample of its statuses. This has
not been measured yet.
```bash
../.venv/bin/python findings_sheet.py --run day1 --spot-check   # ../runs/day1/spot_check.xlsx: 10 test cases of each status
# a reviewer opens it, chooses Agree / Disagree / Unsure in the yellow column of every row and comments on disagreements
../.venv/bin/python findings_sheet.py --run day1 --agreement    # the agreement rate, overall and by status
```
The sample is drawn the same way every time for a given run (PASS, PARTIAL PASS, FAIL; both sets).

## Known limits
- **No run has been graded against the export of 18 Nov or of 4 Dec 2026, or with the live set, yet.** The three scores, the reply
  to a card inside a conversation and the index-site rule below were tested offline and on reports rebuilt from saved
  answers, not on a run against the bot.
- **Earlier runs.** The runs of 5, 11 and 13 Nov 2026 were graded against the export of 3 Nov and the goldens of their
  day. They have not been graded again after the changes of 18 Nov or of 5 Dec. Grading one of them again now reads
  the export of 4 Dec unless `INDEX_EXPORT_DIR` and `API_SNAPSHOT_DIR` name the earlier export and snapshot.
- **Judge marks.** The five judge checks are model calls: a second grading pass of the same answers lands close to
  the first, not on it. How close has not been measured.
- **The judge is not told the date of the run.** A date-dependent answer is judged against the golden as written.
- **One user.** The bot is asked one question at a time; response times are those of a single user, not of load.

## Notes
- Judge cost: the citation check sends the cited pages' text. The full run of 13 Nov 2026 took 911 grading calls and
  184 second-pass calls, USD 74.30 at list price; the run of 5 Nov took 932 judge calls, about USD 67, and its second
  pass about USD 7. Re-grading Correctness and Response flow for every answer cost about USD 18 (9 Nov 2026). Try a
  small run first (`--priority P0`, `--limit`, `--ids`).
- Pages are fetched once and cached for 12 hours in `../data/page_cache/`; the cache also serves the rule re-scoring
  layer.
- DeepEval telemetry is switched off (`DEEPEVAL_TELEMETRY_OPT_OUT=1`); nothing is uploaded to Confident AI.
- `monitor_run.sh [RUN] [seconds]` shows a live view of collection and grading.
- Sites of the index export (`pages.index_domains`): a website counts with the addresses on the `domains` line of its
  `_site.md`. The `web-...` folders (99 in the export of 18 Nov 2026, 1,240 in the one of 4 Dec; pages the bot holds
  outside its website list) have
  no such list and count with the hosts of the pages they hold (fix of 30 Nov 2026). Before the fix 38 official sites
  with 616 exported pages, for example odishatransport.gov.in and delhitourism.gov.in, were not counted as available
  to the bot; no run was graded in that state.
- Work on the live bot's traffic is outside this folder: the plan in `../docs/19-live-traffic-test-plan-20261120.md`,
  the material the live set was built from in `../archive/golden-expansion/` (on the QE's machine, not in git) and,
  outside the repository, the live traces and the audit of live replies in `../../3-live-traffic/`.
