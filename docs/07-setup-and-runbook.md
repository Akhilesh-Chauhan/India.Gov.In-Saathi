# 7. Setup and runbook

*Layout note, 1 Dec 2026: the repository was rearranged (golden/, data/, eval/, runs/, docs/) and the golden check on
live pages (Workflow A), the re-check of a run (Workflow C) and the October builder scripts (Workflow E, steps 1 and 2)
were removed; they are in git history. The paths below are the present ones. The shortest current guide is the
repository's `README.md`; the harness manual is `eval/README.md`.*

## Environment

| Need | Why | State on this machine (4 Nov 2026) |
|---|---|---|
| Python 3.12 + `.venv` with `requirements.txt` (anthropic 1.14.0, boto3 1.43.114, deepeval 4.2.9, openpyxl 3.1.5; playwright was dropped on 1 Dec 2026 with the golden check) | everything | `.venv` created, all imports OK |
| Google Chrome (or `playwright install chromium`, or `CHROME_PATH`) | rendering JavaScript pages in the golden check | Chrome 156 at /usr/bin/google-chrome |
| `poppler-utils` (pdftotext, pdftoppm), `tesseract-ocr` | PDF text and OCR of scanned PDFs | pdftotext 24.02, tesseract 5.3.4 |
| LibreOffice (`soffice` on PATH) | recalculating the report workbooks: `eval/recalc.py`, part of the repository since 9 Nov 2026 (before, `build_reports.sh` borrowed a recalc script from outside the repository) | LibreOffice 24.2 |
| AWS credentials with Bedrock access in ap-south-1 | the judge | in `eval/.env` (gitignored). The first key stopped working on 5 Nov; the key saved on 9 Nov 2026 reaches both the `global.*` and the `in.*` profiles |
| Network access to the Saathi UAT API and to official government sites | collection, page checks | official pages reachable (self-test fetched them); UAT API not probed on 4 Nov |

Setup from a clean clone (repository root):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# Where the system Python is newer than 3.12 or has no venv module (the QE's machine since its upgrade to
# Ubuntu 26.04, Python 3.14): uv venv --python 3.12 --seed .venv && uv pip install --python .venv/bin/python -r requirements.txt
sudo apt install poppler-utils libreoffice-calc # pdftotext for official PDFs; LibreOffice recalculates the report workbooks
cp eval/.env.example eval/.env                 # fill in AWS keys; never commit eval/.env
.venv/bin/python eval/test_scoring.py          # offline checks of the scoring rules: SCORING TESTS PASSED
.venv/bin/python eval/selftest.py              # must print SELFTEST PASSED
.venv/bin/python eval/judge.py --check         # two short Bedrock calls: confirms the judge model answers
# the developers' index export goes to data/citizen-guide-indexed-data_04122026/ (the folder keeps its date)
```

## Secrets and files that stay local

- `eval/.env`: AWS keys (or `AWS_PROFILE`), judge settings, and the Saathi UAT web login (`SAATHI_WEB_USER`,
  `SAATHI_WEB_PASS`, added 4 Nov 2026; used by people checking answers in the browser at
  web.umang.gov.in/citizenbot, not read by any script). Gitignored.
  Also the UMANG production API keys the owner shared on 4 Nov 2026 (`MYSCHEME_API_KEY`, `UMANG_API_KEY`), read only by
  `eval/fetch_api_snapshots.py`; never copy them into `docs/` or a commit.
- `eval/bot_curl.txt`: only for the generic curl adapter (`BOT_ADAPTER=curl`). Gitignored. Not needed for the Saathi
  adapter, which calls the UAT API directly.
- `data/page_cache/`, every run folder under `runs/`, `archive/`, `.venv/`, `.deepeval/`: gitignored.
- Not in git (`.gitignore`, `data/citizen-guide-indexed-data*/`): the bot's index exports. The evaluation reads
  `data/citizen-guide-indexed-data_04122026/` (the export of 4 Dec 2026: 2,191 websites, 68,805 pages, 1.1 GB), so get
  it from the developers; the export of 18 Nov 2026 (830 websites, 34,259 pages), kept beside it during the refresh,
  was removed on 8 Dec 2026. Also not in git: `archive/`. The
  working material of building the v2 test set (grounding tables, rewrite batches and their scripts, which documents
  10 to 14 name under `docs/data/` and `docs/scripts/`) was deleted by the QE in November; of it only the API
  snapshots and `fetch_api_snapshots.py` remain, now in `data/api_snapshots/` and `eval/`.

## Settings (`eval/.env`, read by `config.py`)

| Key | Default | Notes |
|---|---|---|
| `GOLDEN_DATASET` | `golden/golden_dataset.json` (since 3 Dec 2026, document 21) | The golden set the evaluation reads: 498 questions + 25 conversations with their claim lists. Not set in `.env`. `selftest.py` always uses its own six-question file `eval/selftest_golden.json` |
| `GOLDEN_WORKBOOK` | `golden/golden_test_cases_indexed_v2_20261105.xlsx` | Since 3 Dec 2026 the workbook that shows the golden set for reading (`eval/golden_workbook.py`); an evaluation does not open it. From 9 Nov to 3 Dec 2026 it was the file the evaluation read (before 9 Nov, `golden_test_cases_final_20261028.xlsx`) |
| `INGESTED_CSV` | `ingested-websites.csv` | Team export of crawled sites |
| `BOT_ADAPTER` | `saathi` | or `curl` |
| `SAATHI_API` | `https://apigw-uat.umangapp.in/citizen-guidance-be/v1` | read by `saathi.py` |
| `BOT_TIMEOUT` | 60 (config) / 90 (saathi.py) | seconds |
| `BOT_ANSWER_PATH`, `BOT_SOURCES_PATH`, `BOT_INSECURE_TLS` | empty | curl adapter only |
| `AWS_REGION` | `ap-south-1` | |
| `JUDGE_MODEL` | `global.anthropic.claude-opus-5-5` | Bedrock inference profile; `.env` sets the same since 9 Nov 2026 (the earlier key could use only the `in.*` profiles, so the 5 Nov run was graded with `in.anthropic.claude-opus-5`). |
| `JUDGE_EFFORT` | `high` | main cost lever after the model |
| `JUDGE_FALLBACK_MODEL` | `global.anthropic.claude-opus-5` | empty disables the refusal fallback. On this machine: `in.anthropic.claude-sonnet-5`. |
| `JUDGE_PRICE_IN`, `JUDGE_PRICE_OUT` | unset (list prices used) | set to the account's Bedrock rate card |
| `PAGE_CHAR_LIMIT` | 150000 | characters of each cited page sent to the judge |
| `PAGE_CACHE_HOURS` | 12 | reuse window for fetched official pages (a cached fetch error is retried, not reused) |
| `INDEX_EXPORT_DIR` | `data/citizen-guide-indexed-data_04122026` | index export the content checks read (document 5, "What the content checks read") |
| `INDEX_SUPPLEMENT_DIR` | `data/index_supplement` | passages of the bot's index given by the developers after the export, read together with it (document 10) |
| `API_SNAPSHOT_DIR` | latest `data/api_snapshots/<date>` | myScheme / UMANG API snapshot the content checks read; refresh with `eval/fetch_api_snapshots.py` before a run |
| `CONTENT_FROM_INDEX` | 1 | 0 = old behaviour, content checks read live pages only |

## Workflow A: re-check the expected answers before a run (removed)

Until 1 Dec 2026 `eval/golden_check.py` tied every expected answer of the October set to an official page and a dated
copy of it (document 4). The v2 set is grounded in the bot's index export instead (documents 11, 12, 18 and 20), so
the tool, its briefs and its evidence run `golden-20261027` were removed. They are in git history (commit `cc4d08ba`).
Before a run, what has to be current is the index export and the API snapshot:
`.venv/bin/python eval/fetch_api_snapshots.py` takes a new snapshot.

## Workflow B: evaluation run

One command does it all (since 9 Nov 2026; `eval/README.md` has the details):

```bash
cd eval
RUN=umang-$(date +%Y%m%d)
./run_all.sh $RUN --ids Q-001,Q-258,MT-06 --no-cost   # smoke: a few test cases first (about USD 2)
./run_all.sh $RUN --no-cost                           # everything; answers already collected for $RUN are kept
./monitor_run.sh $RUN 15                              # second terminal: live view of collection and grading
./run_all.sh $RUN-again --answers-from $RUN --no-cost # grade the same saved answers again as a new run (bot not asked)
```

**What reproduces, and how exactly (12 Nov 2026).**

| You want | Command | Bot / judge calls | Result |
|---|---|---|---|
| The reports of a graded run again | `./build_reports.sh RUN` | none | identical: re-deriving `indexed-v2-full-20261111` from its saved grades gave 0.611 again with no grade different |
| The same answers graded from scratch | `./run_all.sh NEW --answers-from RUN` | judge only (about USD 67 for a full run) | the same method with no step by hand; rule checks and scoring arithmetic identical; judge marks can differ a little, so the score is close, not equal. How much the judge moves on identical answers has not been measured (open item, document 9) |
| A new measurement of the bot | `./run_all.sh NEW` | bot and judge | differs: the bot answers the same question differently from run to run (a test case's composite moved by 0.25 SD between the 5 and 11 Nov runs) |

Running `run_all.sh` with the name of a run that is already graded keeps its answers and grades everything again; the
earlier grades and, since 12 Nov 2026, the earlier second-pass records are set aside as `*.superseded-<time>`, so the
failure groups in the reports follow the new grades. Use a new run name to keep a result.

`run_all.sh` asks the bot (then once more for failed bot calls), grades with `run_eval.py` (then judges again only the
checks whose judge call failed: `--retry-errors`, up to three times while it helps), runs `facts_split.py` (twice, so
a failed judge call is retried) and `build_reports.sh`. No setting has to be exported: the golden dataset, judge and API defaults come from `config.py`
and `.env`. The same steps by hand:

```bash
../.venv/bin/python collect.py --run $RUN --priority P0 --limit 25           # smoke: a few answers first
for p in P0 P1 P2; do ../.venv/bin/python collect.py --run $RUN-$p --priority $p & done   # parallel shards (optional)
../.venv/bin/python collect.py --run $RUN-conv --scenarios; wait
#   or a single folder: collect.py --run $RUN ; collect.py --run $RUN --scenarios ; each again with --retry-errors
../.venv/bin/python run_eval.py --run $RUN --no-judge                        # free rule checks
../.venv/bin/python run_eval.py --run $RUN                                   # judged (paid); progress.py --run $RUN --watch 15
../.venv/bin/python run_eval.py --run $RUN --retry-errors                    # judge again only the checks that came back ERROR
../.venv/bin/python run_eval.py --run $RUN --count-errors                    # how many checks still have no grade
../.venv/bin/python facts_split.py --run $RUN                                # second pass on correctness failures
./build_reports.sh $RUN                                                      # or --no-cost: pages without cost
```

**When the judge fails (13 Nov 2026).** A failed judge call leaves that one check as ERROR, without a grade. The retry
judges again exactly those checks, each on its own test case; a grade that was given is never judged a second time.
(Until 13 Nov the retry judged every failed check type again on every test case that had a failure. On that evening
Bedrock answered "503 - unable to process your request" for 749 of 1,114 checks, and the retry started all 1,114
again.) Before each judged pass the judge model is tested; while it does not answer, grading waits and tests again
every four minutes, at most `JUDGE_WAIT_MIN` minutes (`.env`, default 120). Still down then: `run_all.sh` stops before
the second pass and the reports with everything saved, and says so. To complete the run later:

```bash
./run_all.sh $RUN --finish        # nothing asked, no saved grade judged again: only the failed checks, then second pass and reports
```

**When the AWS session runs out (6 Dec 2026).** The temporary session in `eval/.env` lasted about four hours, and a
run on both test sets takes five to six. Asking the bot needs no AWS access; grading does. `run_all.sh` tests the
judge before it asks (`judge.py --check`) and only reports a refusal there. If AWS refuses the access when grading
starts or while it runs, the run stops with everything saved (exit status 4) and prints the command that goes on once
a fresh session is in `eval/.env`: the same command again, or `./run_all.sh $RUN --finish` when some checks are left
without a grade. In practice: start the run, put in a fresh session when the asking is nearly done (about two hours),
and once more if the run stops.

**Grading answers that are already saved (6 Dec 2026).** `./run_all.sh NEW_RUN --answers-from OLD_RUN` asks the bot
nothing and leaves `OLD_RUN` and the dataset's answers as they are. It copies `from_traces.jsonl` too, where
`OLD_RUN` has one, so the answers are graded as the bot's traces record them. For the answers of 4 Dec:
`./run_all.sh graded-20261204 --answers-from answers-both-sets-20261204`. If the run stops before any grade was
given, the same command goes on; once grades exist, `./run_all.sh NEW_RUN --finish` does.

If shards were used, `recheck.py prepare/plan/stage/build` is the tool that merges them (treat the first collection as
BASE on a later day).

`eval/monitor_run.sh [run] [seconds]` (added 5 Nov 2026) shows answers collected against the total, answer kinds, unanswered
'which State?' replies, latency, speed and ETA (from the answers' own timestamps, so it can be restarted at any time) and
the last log lines; once `run_eval.py` starts it shows `progress.py` too, and it exits when grading is done. `--once`
prints a single snapshot.

Cost control: start with `--priority P0` or `--limit`; watch `progress.py` (it projects the total from the share of
citation and correctness checks done); set `JUDGE_PRICE_IN/OUT` so the sheets show the real rate; the Citation support
check is the expensive one.

## Workflow C: re-check an existing judged run on a later day (removed)

`recheck.py` asked every question again and graded only the answers that changed (document 5, section 5). It was last
used in October; the runs of November were full runs compared pair by pair. Removed on 1 Dec 2026, in git history.

## Workflow D: share results

`./build_reports.sh RUN --no-cost` leaves grading tokens and cost off the two pages (they stay in report.xlsx); then
send `runs/RUN/saathi-findings.html`, `runs/RUN/saathi-detailed-report.html` and `runs/RUN/findings_by_test_case.xlsx`.
The mode that moved cost into a separate `grading_cost.xlsx` (`--shared`) was removed on 8 Dec 2026.
Optional `runs/RUN/run_notes.json` with `{"latency": "..."}` adds a note about response times.

## Workflow E: extend the test set

1. Add the test cases to `golden/golden_dataset.json` (since 3 Dec 2026, document 21): a new entry under `questions`
   or `conversations`, with a new id and its `evidence`, and a line under `changes`. The expected answer must rest on
   the index export or the API snapshots (documents 12 and 20 show how). Then `eval/golden_workbook.py check` and,
   after step 4, `eval/golden_workbook.py update`, which adds the rows to the workbook. (Until 3 Dec 2026 the rows
   were added to the workbook by hand, on "Test Queries" or "Conversation Scenarios" and "Final golden".)
2. (Until 1 Dec 2026 the October builder scripts `queries_*.py` and `build_golden_tests.py` generated the first
   workbook. They were removed with the October set and are in git history.)
3. Nothing in the harness needs a code change for new test cases; `SourceRecall` applies automatically to those with
   `expected_sources.index_chunk_url` and `ResponseFlow` to PROC/USE questions.
4. A new row, or a row whose question or golden answer changed, has no current claim list for Correctness & behaviour
   (document 6). `run_all.sh` drafts it before grading (`claims.py build --run RUN`, about USD 0.03 per test case); it is
   marked `pending` until someone reviews it with `claims.py export` / `import`.

## Verification performed on 4 Nov 2026

| Check | Result |
|---|---|
| `.venv` + `pip install -r requirements.txt` | OK, deepeval 4.2.9 imports |
| `golden_check.py selftest --run x` | GOLDEN CHECK SELFTEST PASSED |
| `golden_check.py status --run golden-20261027` | 526 of 526 checked, every quote found; page copies kept 0 (snapshots absent); 3 kept answers with uncovered figures (Q-067, Q-092, Q-380) |
| `eval/selftest.py` | 8 of 9 checks OK; "invented figure fails" came back NA instead of F because `https://uidai.gov.in/images/Aadhaar_Enrolment__and__Update__-__English.pdf` returned HTTP 503 (the fee sheet now lives at `https://backend.uidai.gov.in/get/files/media/document/2026-09/Aadhaar_Enrolment__and__Update__-__English.pdf`, HTTP 200). The harness logic is intact; the self-test's hard-coded URL needs updating. |
| Tools | Chrome 156, LibreOffice 24.2, pdftotext 24.02, tesseract 5.3.4, recalc.py present |
| Bedrock access (`test_judge.py`, since 8 Dec 2026 `judge.py --check`) | Confirmed 4 Nov 2026 with `in.anthropic.claude-opus-5` (6.1 s, 538 in / 440 out tokens, about USD 0.014 per call at list price) and `in.anthropic.claude-sonnet-5` (1.6 s, about USD 0.002). Both returned the expected FAIL verdict on the stale-MSP probe. The `global.anthropic.*` profiles (Opus 5.5, Opus 5, Sonnet 5.5, Haiku 5.5) are refused with HTTP 403 by an explicit deny in the AWS organization's service control policy. |
| Saathi UAT API | not probed |

## Verification performed on 9 Nov 2026: the framework runs on its own

After the scoring changes of 6-9 Nov were folded into the scripts (one-command `run_all.sh`, `recalc.py` in the
repository, the v2 workbook as the default, judge-error and bot-error retries, the findings page's wording taken from
the run's own data), nothing has to be set or run by hand:

| Check | Result |
|---|---|
| `test_scoring.py` | 67 of 67 |
| `selftest.py` (always on the October workbook) | 9 of 9 (SELFTEST PASSED) |
| `golden_check.py selftest` and `status --run golden-20261027` | passed; 526 of 526 checked on `golden_test_cases_final_20261028.xlsx` (read from the run's `workbook.txt`) |
| `./build_reports.sh indexed-v2-full-20261105 --no-cost` (5 Nov run, nothing exported) | every workbook value identical to the reports built by hand; detailed page identical; findings page text identical |
| `apply_overrides.py` on a copy of the 5 Nov run | `results.jsonl` identical; `report.xlsx` rebuilt by the script itself |
| `./run_all.sh pipeline-check-20261109 --ids Q-001,Q-258,Q-462,Q-036,Q-078,Q-113,Q-211,MT-06 --no-cost` | live bot and judge, no step by hand: 7 answers and 1 conversation, 20 judge calls (USD 1.26) + 4 second-pass calls (USD 0.06), 0 errors, workbooks recalculated with 0 formula errors, status formula = `scoring.status()` on every row, chatbot score 59% (95% range 34%-83%, 8 test cases). Q-258 came back as the fixed safety reply and was handled by the owner's rule without any override |
| Re-deriving that fresh run with every layer (`apply_overrides.py` on a copy) | 0 grades changed: the fixed-reply rule, link re-scoring, recall credit and conversation turn scores are all part of a normal run |
| `BUDGET=200 ./build_reports.sh pipeline-check-20261109 --shared` (mode removed on 8 Dec 2026) | `grading_cost.xlsx` written and recalculated, 0 formula errors |
| Both HTML pages of both runs in headless Chrome, 1300 px and 390 px | no console errors, no sideways scrolling |

The check run is kept in `runs/pipeline-check-20261109/` as an example of a fresh run's reports.

## Verification performed on 11-12 Nov 2026: fixed claim lists, guard and review path

After the changes of 11 Nov (fixed claim lists and the relaxed omission rule, the review of the lists, the guard for
the index export, the figures check, the eight corrected goldens), the framework was checked again from end to end.
Nothing has to be set or run by hand.

| Check | Result |
|---|---|
| `test_scoring.py` | 118 of 118 (47 new: fixed-list grading, omission as a missing claim, conditional claims, claim-list file, figures check, reworded questions, replies to the bot's question card, the card shown to graders, source link not needed for a question, the index supplement of 13 Nov) |
| `selftest.py` | 9 of 9 |
| `GOLDEN_CLAIMS=<copy without Q-001> ./run_all.sh pipeline-check-20261112 --ids Q-001,Q-153,Q-258,Q-110,Q-320,Q-462,Q-036,MT-06 --no-cost` | live bot and judge, no step by hand: 7 answers and 1 conversation; the missing claim list was drafted by the run itself (1 call, USD 0.04); "7 of 7 answers graded against their fixed claim list"; 18 judge calls (USD 0.98) + 5 second-pass calls (USD 0.09); 0 errors; both workbooks recalculated with 0 formula errors |
| Grades of that run read one by one | conditional claims applied where their case arose (Q-110: the 18-59 band was given as current) and skipped where it did not; the corrected PM-KISAN golden accepted the 24th instalment as the answer (Q-153); the fixed safety reply passed (Q-258) |
| Status in `findings_by_test_case.xlsx` against `scoring.status()` | the same on all 8 rows |
| `INDEX_EXPORT_DIR=/nonexistent ./run_all.sh guard-test --ids Q-001` | stops before asking the bot anything, with the message naming the missing export; no run folder is created |
| A changed golden | the eight PM-KISAN goldens corrected on 11 Nov were reported "out of date" by `claims.py status` and drafted again by `claims.py build` (8 calls, USD 0.30) |
| Review path | `claims.py export`, decisions written into the workbook, `claims.py import --approve --by ...`: 144 lists changed, 203 approved; `claims.py stale --run RUN` then listed the 150 answers to re-grade in each run, and none after the re-grade |
| A Correctness re-grade (`run_eval.py --metrics "Correctness & behaviour" --merge --ids ...`) | merged the new grades, set aside the second-pass records of the re-graded answers and judged again those that still fall short, in the same command |
| Both HTML pages of the two full runs and of the check run in headless Chrome | no console errors |

The check run is kept in `runs/pipeline-check-20261112/` as the current example of a fresh run's reports
(`pipeline-check-20261109` predates the fixed claim lists).
