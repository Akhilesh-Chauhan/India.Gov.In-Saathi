# Namaste Bharat (Saathi) evaluation framework

Tests the Namaste Bharat assistant of UMANG (earlier called Saathi and Citizen Guide) against a golden set of citizen
questions. The framework asks the assistant every question, grades each answer with rule checks and a model judge
(Claude on Amazon Bedrock, through [DeepEval](https://github.com/confident-ai/deepeval)), and builds the reports.

## Layout

| Folder | What it holds | In git |
|---|---|---|
| [golden/](golden/) | The golden dataset: `golden_dataset.json`, the one file the test cases are read from (questions, conversations, expected answers, claim lists), and the workbook that shows it for reading | Yes |
| [data/](data/) | What the checks read: the assistant's index export, the API snapshots, the list of crawled sites | Yes, except the index export (612 MB) and the page cache |
| [eval/](eval/) | The code: asks the assistant, grades, builds the reports. Manual: [eval/README.md](eval/README.md) | Yes |
| [runs/](runs/) | The results, one folder per run: answers, grades, reports. See [runs/README.md](runs/README.md) | No |
| [docs/](docs/) | The knowledge base: scoring rules, decisions, write-ups of the runs. Start with [docs/README.md](docs/README.md) | Yes |
| `archive/` | Kept on the QE's machine and not needed to run: restore points of the golden workbook, the material the live set was built from, the check of the index export against the live websites | No |

`eval/.env` holds the secrets (AWS keys for the judge, API keys for the snapshots). It is never committed.

## Quick start

```bash
# once, from this folder
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt     # Python 3.12
cp eval/.env.example eval/.env                                         # then fill in the AWS keys
sudo apt install libreoffice-calc poppler-utils                        # report workbooks; official PDFs
# place the developers' index export at data/citizen-guide-indexed-data_04122026/ (the folder keeps its date)

# check the installation
.venv/bin/python eval/test_scoring.py      # must end: SCORING TESTS PASSED
.venv/bin/python eval/selftest.py          # must end: SELFTEST PASSED
.venv/bin/python eval/judge.py --check     # two short judge calls: checks the AWS access in eval/.env

# run
cd eval
./run_all.sh my-run-20261205               # every test case; results in ../runs/my-run-20261205/
./run_all.sh trial --priority P0 --limit 20   # a small trial first
./build_reports.sh my-run-20261205         # rebuild the reports from the saved grades, at no cost
```

A full run asks the assistant about 500 questions and 25 conversations one at a time and makes about 1,900 judge
calls. The run of 13 Nov 2026, with 360 test cases, took about 4.5 hours and USD 74 in judge calls; see "The run of
6 Dec 2026, and starting the next one" below for the grading time and cost on both sets and for the AWS session,
which can be shorter than a run that also asks the bot.

## The golden dataset

`golden/golden_dataset.json` holds 498 questions and 25 conversations, and is the only file the evaluation reads its
test cases from (since 3 Dec 2026). Every expected answer is written from what the assistant can read: its index export
and the two APIs.

| Set | Test cases | Where from |
|---|---|---|
| Designed set | 347 questions (`Q-...`), 13 conversations (`MT-...`) | Written for the evaluation |
| Live set | 151 questions (`L-...`), 12 conversations (`L-MT-...`) | Questions real users asked the live assistant, 15 to 20 Nov 2026 |

Each question in the file has its expected answer (`reference`), the evidence, the expected sources and its claim
list: what a good answer must state and do, which the judge marks. The field `origin` tells the two sets apart, and
the reports give a score for each set and for both. The file's own header explains every field.

**Two ids (7 Dec 2026).** Every test case has a sequential **Test ID**, TC-001 to TC-523, and its **Golden dataset
ID**, the key it has always had (Q-006, L-012, MT-05, L-MT-03). The golden workbook and every report show the Test ID
first and the Golden dataset ID beside it, so a row in one maps to the other and to the JSON (fields `test_id` and
`id`). Test IDs follow the sets: designed questions TC-001 to TC-347, designed conversations TC-348 to TC-360, live
questions TC-361 to TC-511, live conversations TC-512 to TC-523. The framework, the run folders, the claim lists and
the documents before 7 Dec work with the key, which never changes. A Test ID is stored, so a test case keeps it from
run to run; a new test case gets the next number, and `eval/golden_workbook.py renumber --apply` closes the gaps that
removed test cases leave. `--ids` on the command line takes either id (`--ids TC-004,Q-152`).

When a run asks the assistant, each answer is saved with its test case in this file (`bot_response`: the newest answer,
overwritten by the next run) and in the run's own folder `runs/<run>/`, which keeps it for good. Grading takes the
answer from this file while it is still that run's answer.

`golden/golden_test_cases_indexed_v2_20261105.xlsx` shows the same test cases as a workbook, for reading and for the
owner's sign-off; the evaluation does not open it. To change a test case, edit the JSON, then:

```bash
.venv/bin/python eval/golden_workbook.py check     # the file is sound; where the workbook now differs
.venv/bin/python eval/claims.py build              # drafts again the claim lists the change made out of date
.venv/bin/python eval/golden_workbook.py update    # the workbook shows the change
```

Edits made in the workbook are taken into the JSON with `eval/golden_workbook.py import --apply`
([eval/README.md](eval/README.md), "The golden dataset").

## Results so far

The chatbot score is given for the designed set (360 test cases) and for both sets together (523 test cases, since
the live set was added); each cell is the score, its 95% range, and pass / partial / fail.

| Run | Designed set | Both sets | Write-up |
|---|---|---|---|
| 5 Nov 2026 | 0.602 (0.573 to 0.631), 110 / 130 / 120 | live set not yet there | [docs/13](docs/13-full-run-v2-20261105.md) |
| 11 Nov 2026 | 0.633 (0.605 to 0.660), 115 / 141 / 104 | live set not yet there | [docs/14](docs/14-full-run-v2-20261111.md) |
| 13 Nov 2026 | 0.700 (0.673 to 0.727), 159 / 129 / 72 | live set not yet there | [docs/17](docs/17-full-run-v2-20261113.md) |
| 6 Dec 2026 (answers of 4 Dec) | 0.682 (0.654 to 0.711), 150 / 129 / 81 | 0.614 (0.587 to 0.640), 179 / 181 / 163 | none yet; reports in `runs/graded-20261204/` |

The run of 6 Dec is the first to include the live set: on its 163 test cases the score is 0.463 (0.413 to 0.513),
29 / 52 / 82. Its figures include one re-grade of 7 Dec 2026: Q-010 (TC-008), whose closing cautions had been graded as
legal advice (QE decision: a caution is not advice; docs/06); its correctness went from 0 to 1.0. The reports state the both-sets score beside the designed set's wherever the score is the headline
(QE, 6 Dec 2026). The run graded the answers the bot gave on 4 Dec against the goldens as refreshed from the index
export of 4 Dec, so its difference from 13 Nov on the designed set is not a like-for-like change of the bot: the
answers, the index and 102 expected answers all changed in between.

## The run of 6 Dec 2026, and starting the next one

The framework is set up for both test sets against the index export of 4 Dec 2026 (state of 6 Dec 2026): the export
and the API snapshot of 5 Dec are in `data/`, all 498 claim lists are current and reviewed, the workbook is in step
with the dataset, and the tests pass.

**The run `graded-20261204` is done** (6 Dec 2026, 10:26 to 11:58, no errors, about USD 97 in judge calls). The bot
was asked all 498 questions and 25 conversations on 4 Dec 2026, from this same index, and the answers were then taken
into the dataset as the bot's own traces record them (`runs/answers-both-sets-20261204/`). The run graded those
answers. It did not ask the bot. This is how it was started, and how to grade a saved set of answers again under
another run name:

```bash
# 1. a fresh AWS session in eval/.env (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN), then:
cd eval
../.venv/bin/python judge.py --check          # must say: The judge model answers
# 2. grade the saved answers of 4 Dec under a new run name (the bot is not asked; the dataset's answers stay as they are)
./run_all.sh graded-20261204 --answers-from answers-both-sets-20261204
```

- **Which text is graded.** The answers as the traces record them, the same text the dataset holds in
  `bot_response`: `--answers-from` copies `from_traces.jsonl` with the answers (since 6 Dec 2026; before that it graded
  the answers as first collected, which read differently in 63 of the 498). They were collected in final-answer mode:
  every question card was answered, also where a test case scores the card itself; the graders see the card and the
  answer that followed.
- **Time and cost.** Grading both sets took 1 hour 32 minutes and about USD 97 in judge calls on 6 Dec (USD 74 for
  the 360 test cases of 13 Nov).
- **The AWS session may run out first.** The temporary session lasted about four hours on 6 Dec. Start with a fresh
  one. If AWS refuses the access, the run stops with everything saved (exit status 4) and prints the command that
  goes on once a fresh session is in `eval/.env`: the same command again when no grade was given yet,
  `./run_all.sh <run> --finish` when some checks are left without a grade. A run name that already holds grades is
  refused: `graded-20261204` cannot be started again, take a new name.
- **Q-152 (repo rate)** was confirmed on rbi.org.in on 6 Dec 2026 (6.00%); check it again before a run after
  5 February 2027, the next policy meeting.

**To ask the bot again instead** (a new set of answers, for example after the developers change the bot):
`./run_all.sh full-both-sets-<date>`, after a trial with `--priority P0 --limit 20`. Asking takes about two hours
more and needs no AWS access; `run_all.sh` tests the judge before it asks and only reports a refusal there. Each new
answer replaces `bot_response` of its test case, and the passages of 4 Dec (`retrieve_context`) are removed with the
answer they belonged to; `eval/import_traces.py` brings in the new ones from the bot's traces.

Still open: the goldens changed in the refresh carry the QE's sign-off of 6 Dec 2026
([docs/22](docs/22-index-refresh-20261204.md)); the product owner's sign-off is still pending on the goldens changed
on 18 Nov and on the live set. The points for the developers are in docs/22.
