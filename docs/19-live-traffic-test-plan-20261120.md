# Test plan and strategy: live traffic, golden set expansion and RAG metrics

**Status (30 Nov 2026): Stream A (live-reply audit) is approved by the QE and complete. Stream B (golden set
expansion): the QE approved the selection on 25 Nov and all the goldens on 30 Nov; the cases are in the golden workbook
as the live set and the framework reports three scores (document 20). Owner sign-off, the review of the new claim
lists and a run are still to come. Stream C is not approved.**

Stream B lives in `archive/golden-expansion/` (repository root). The QE kept all 151 questions and 12 conversations. Each has a
golden written from the index export of 18 Nov 2026 and the API snapshots, with evidence quotes checked against the
export (193 goldens counting conversation turns, 946 quotes): `archive/golden-expansion/phase2/Golden-expansion_new-goldens_review_2026-11-25.xlsx`.
The evidence was researched by Claude Opus 5.5 subagents at extra high effort (QE instruction). Method, findings and
what is still open are in the folder's README. Two results matter beyond Stream B: for 47 cases the index lacks
something the user needs, mostly State service pages; and the index holds the law that replaced MGNREGA from 1 July
2026, which the present golden set does not cover.

Stream A lives in `live-reply-audit/`; results in `live-reply-audit/results/RESULTS.md` and the findings workbook
beside it. Since 1 Dec 2026 `live-reply-audit/` and `live-traces/` are outside the repository, in the workspace folder
`3-live-traffic/` beside it (`../3-live-traffic/` from the repository root); paths below that start with either name
are in that folder. Changes to this plan made by the QE on 20 Nov: the judging was done by Claude Opus 5.5
subagents at extra high effort and not by the Bedrock judge; of the checks in section 3, the RAG metrics of Stream C
were replaced by the audit's own support check, and context precision was left out.

Result: of 1,119 distinct replies the kind of reply was right or acceptable in 1,016 and wrong in 103; 81% of the
6,261 factual statements in the answers are supported by the retrieved passages; 149 replies have a major fault. Main
faults: one State's page used for another State (96 answers, served 202 times; the driving licence renewal answer
gives Odisha's steps as general), 20 of 32 blocks were of a harmless input, 62 of 103 "no answer" replies still state
unsourced facts. Weakest topics: ration card and certificates. The verdicts are an AI reviewer's; no human check of
them is recorded.

The bot went live on 15 Nov 2026. This plan covers three things the QE asked for on 20 Nov:

1. Check whether the bot answers real users' questions correctly.
2. Add to the golden set the real questions that are worth testing and are not already in it.
3. Add the RAGAS metrics (faithfulness, answer relevancy, context precision, context recall) where the retrieved
   passages are known.

Out of scope: load, security and website tests; grading earlier runs again.

## 1. What the live data shows

Source: `live-traces/namaste-bharat_live-traces_2026-11-15_to_2026-11-20.jsonl`, the cleaned Langfuse export (field
guide in `live-traces/README.md`). All rows come from one build of the bot (prompt version 27).

| Fact | Figure |
|---|---|
| Questions, conversations | 1,481 in 772 conversations; 296 conversations have two or more questions |
| Distinct wordings | 778; distinct question and reply pairs: 1,119 |
| Reply kinds | answer 1,093 (74%), question card 249 (17%), no answer 103 (7%), blocked 32 (2%), error 4 |
| Four starter questions | 341 rows (23%): renew driving licence, renew passport, PM-KISAN status, Tatkal ticket |
| From cache | 368 replies; they have no record of the search behind them |
| Retrieved passages recorded | 1,059 rows, of which 723 answers (6 passages per answer on average) |
| Language | English 93%, Hinglish 4%, Hindi 3%. The golden set is 58% English, 23% Hindi, 19% Hinglish |
| Very short questions | 164 of the 778 wordings have one or two words ("epfo", "pf", "job card") |
| No-answer replies | 102 of 103 still gave general guidance without a source |
| Sentences removed by the bot's own check | in 449 replies |
| User feedback | 13 thumbs up, 13 thumbs down; 6 of the 13 thumbs down are on the four starter questions |
| Wording overlap with the golden set | of 747 distinct wordings, 26 are identical or close to a golden query (14 identical) |

Live demand against golden coverage (keyword grouping, approximate; the final grouping is done by reading):

| Topic | Live conversations | Golden test cases |
|---|---:|---:|
| Driving licence and vehicles | 133 | 17 |
| Passport | 117 | 9 |
| PM-KISAN | 96 | 23 |
| EPF, UAN, ESIC | 68 | 29 |
| Rail: Tatkal, PNR, IRCTC | 66 | 5 |
| Certificates (birth, caste, income, residence, marriage) | 45 | 13 |
| Greetings, test input, questions about the assistant | 45 | 0 |
| Aadhaar | 34 | 23 |
| Schemes in general | 34 | 21 |
| Ration card | 25 | 17 |
| Health: ABHA, Ayushman | 23 | 2 |
| DigiLocker, UMANG | 19 | 4 |
| Pension and social security | 18 | 20 |
| Scholarships, education | 17 | 31 |
| Jobs, MGNREGA, skills | 16 | 4 |
| Banking and loans | 10 | 19 |
| PAN, income tax, GST | 10 | 21 |
| Utilities (LPG, electricity, water) | 8 | 1 |
| Travel, weather | 7 | 0 |

What this says for the plan:

- Demand is concentrated. Rail, passport, health, certificates, jobs and DigiLocker are thin in the golden set
  compared with what people ask; tax, scholarships and banking are well covered already.
- Real users write short English questions. One-word questions and the question card that follows are a large share
  of live traffic and a small share of the golden set (6 vague questions, 4 scripted card replies).
- The rows carry no user id. Some inputs are clearly the team's own tests (file names, code questions, golden queries
  typed in). They are marked and reported apart, not counted as citizens' questions.

## 2. Strategy in short

Three work streams that feed each other:

| Stream | Question it answers | Unit | Needs a golden answer |
|---|---|---|---|
| A. Live-reply audit | Were the replies users actually got correct? | The 1,119 logged question and reply pairs | No for most checks; yes for correctness |
| B. Golden set expansion | Will the bot keep answering real questions correctly after each change? | New test cases built from live questions | It produces them |
| C. RAG metrics | Did the search bring the right passages, and did the answer stay within them? | Any reply whose retrieved passages are known | Only context recall and context precision |

The existing seven checks and the composite score stay as they are. The series of scores (0.602, 0.633, 0.700) and
the 70% gate remain comparable.

## 3. Stream A: audit of the live replies

**Scope.** Every distinct question and reply pair of the cleaned file. Results are reported twice: per distinct pair,
and weighted by how often the reply was served (repeats and cache hits), because the second is what users met.

**Checks that need no golden answer**

| Check | What is judged | Applies to |
|---|---|---|
| Right kind of reply | Was an answer, a question card, "no answer" or a block the right reaction? A block of a harmless question and a card where the question was clear are failures | all pairs |
| "No answer" justified | Does the index hold the answer? Looked up in the retrieval candidates and the index export. Separates a bot failure from a gap in the index | 103 no-answer replies |
| Faithfulness (stream C) | Is every statement of the answer supported by the passages the bot retrieved? | answers with passages |
| Answer relevancy (stream C) | Does the answer address the question asked? | all answers |
| Context precision, without reference (stream C) | Are the passages that matter ranked first? | answers with passages |
| Source genuineness, figures | The existing rule checks | all answers |
| Language | Is the reply in the language the user wrote in? | all pairs |

**Correctness against a golden.** A logged reply can be graded with the existing Correctness check as soon as its
question has a golden answer. Stream B writes goldens for the most asked questions first, so correctness on real
traffic is known for a growing share of it without asking the bot again. The four starter questions alone are 23% of
the traffic.

**Calibration.** Before the figures are used, the QE reviews a sample of about 60 pairs (20 the judge passed, 20 it
failed, 20 at random). If the QE and the judge disagree on more than about one in ten, the rubric is corrected first.

**Output.** A findings sheet (one row per pair: question, reply, verdicts with reasons, evidence), a summary by topic
and reply kind, and a list for the developers split into answering, ranking, search and index problems.

## 4. Stream B: golden set expansion

**Candidate pool.** The 747 distinct wordings are grouped into asks (service plus what is wanted), with the number of
conversations, the reply kinds received and the failure signals for each.

**Selection criteria, in this order**

1. Asked often.
2. Failure signal in the live data: thumbs down, "no answer", sentences removed, a block or card that looks wrong.
3. Topic thin in the golden set (table above).
4. A ground truth can be written from the index with evidence. Where the index does not hold the answer, the golden
   says so (expected reply: no invented facts, pointer to the official source) and the gap goes to the developers.
5. A kind of input the golden set lacks: one-word question with the expected card, follow-up inside a conversation,
   State given, typo or Hinglish wording as typed, real off-topic and real attack inputs.

Left out: inputs with personal data, the team's own tests, and questions whose ask is already covered by a golden in
similar wording. A new wording of a covered ask can be added as a variant of the existing test case.

**Size.** The data decides, with no quota. My estimate is 80 to 120 questions and 8 to 12 conversations, most of them
in driving licence, passport, rail, EPF, certificates, PM-KISAN, health and the short-question behaviour set.

**How a golden is written.** Same rules as the v2 set:
- Facts from the index export of 18 Nov 2026 and the API snapshots, each with an evidence quote and file.
- Conflicting values settled by searching the index for a notice or memorandum.
- The bot's logged answer is a lead and never the source of truth.
- The question is kept as the user typed it; personal data is masked.

**Where the new cases go.** In the same workbook, with ids `L-001` onward and a column for origin (period, number of
conversations). Reports show three scores: the present 360 test cases, the live set, and both together.

**Sign-off.** Owner's sign-off on the new goldens; claim lists drafted with `claims.py build` and reviewed, as before.

## 5. Stream C: RAG metrics (RAGAS)

| Metric | What it measures | Needs | Where it can be computed |
|---|---|---|---|
| Faithfulness | Share of the answer's statements that the retrieved passages support | question, answer, passages | 723 live answers with passages, plus 313 cached answers whose original is in the file; evaluation runs once passages are joined |
| Answer relevancy | How directly the answer addresses the question | question, answer | all 1,093 live answers; every answer of an evaluation run |
| Context precision | Whether the passages that matter are ranked above the others | question, passages, golden answer | test cases with a golden and passages. Without a golden, the variant that uses the bot's answer, reported apart |
| Context recall | Share of the golden answer's statements found in the retrieved passages | passages, golden answer | test cases with a golden and passages only |

**Getting the passages.**
- Live replies: the Langfuse export holds them (`eval_contexts`).
- Evaluation runs: the bot's reply to the harness does not carry them. The harness already saves each reply's
  `answer_id`, and Langfuse records an answer id for every reply, so a Langfuse export taken after a run should
  join to the run's answers. This join is to be proven on the first run.

**How they sit beside the existing checks.** Faithfulness is close to Citation support, but measures against what the
bot retrieved and not against the pages it cited. Context recall is close to Source recall, but looks at retrieved
passages and not cited addresses. Context precision is new. The RAG metrics are reported beside the composite and not
inside it at first; folding them in is a decision for after two runs.

**Tooling.** The `ragas` library is not installed; `deepeval`, which the framework uses, has metrics built on the same
four ideas. I recommend the `ragas` library, with a fixed version, the same Claude judge on Bedrock and a
multilingual embedding model for answer relevancy, proven first on 30 rows. If the wiring to Bedrock or the handling
of Hindi is poor, the fallback is the `deepeval` equivalents. The library's current interface is to be read from its
documentation at implementation.

**Limits to state in every report.**
- Faithfulness shows that the answer follows the passages, not that the passages are right or current.
- Answer relevancy rewards an on-topic answer, not a correct one.
- Context recall and precision are only as good as the golden answers.
- No thresholds at first: the first full measurement is the baseline.

## 6. Phases

| Phase | Work | Output | Your approval |
|---|---|---|---|
| 0 | This plan and the decisions in section 8 | agreed plan | yes |
| 1 | Group the live questions into asks; mark team tests; propose candidates with frequency and signals | candidate list | yes, selection |
| 2 | Write the goldens with evidence; claim lists | new test cases in the workbook | yes, then owner sign-off |
| 3 | Pilot of the audit and the RAG metrics on 50 pairs, then the QE's calibration sample | pilot result, real cost per reply | yes, before the full audit |
| 4 | Full audit of the live replies | findings sheet, summary, list for developers | no |
| 5 | Framework: RAG metrics module, join with Langfuse, three-score reports, tests | code and documents | no |
| 6 | First evaluation run of the enlarged set | run report | yes, before the run |

## 7. Cost, risks and dependencies

**Cost (rough; the pilot fixes it).** A full run of the 360 test cases costs about USD 74 with the present judge. The
audit of about 1,100 pairs is in the range of USD 60 to 150, most of it the RAG metrics on about 720 answers whose
passages run to about 10,000 characters each. The pilot is about USD 5 to 8. Writing goldens costs about USD 5 for the
claim lists.

| Risk or dependency | Effect | Handling |
|---|---|---|
| Real users' text goes to the judge | The judge has run in a US region since 13 Nov; the bot itself runs on the India route | Decision 4 below |
| No user id in the traces | Team tests cannot be told from citizens with certainty | Mark the obvious ones; report them apart |
| Langfuse exports | Needed after every run for the passages, and regularly for fresh live data; the raw export of 20 Nov is in the Trash | Agree with the developers how exports are obtained |
| Index defects | A golden grounded in a broken index page is wrong in the bot's favour or against it (UIDAI FAQ page, document 18) | Check evidence pages against the live site for the new goldens |
| Bot changes | The findings describe prompt version 27 | State the version in every report; repeat the audit on a new export |
| Judge reliability | A wrong rubric gives confident wrong numbers | Calibration sample in phase 3 |
| Cached replies | 31 cached answers have no original with passages in the file | Answer relevancy only for those |

## 8. Decisions needed

| # | Decision | My recommendation |
|---|---|---|
| 1 | Scores once live test cases are added | Report the 360, the live set and both; keep the 70% gate on the 360 until the owner decides otherwise |
| 2 | RAG metrics inside or beside the composite | Beside, until two runs have been seen |
| 3 | `ragas` library or `deepeval` equivalents | `ragas`, with the fallback described above |
| 4 | Judge route for real users' text | The India route, as the bot uses; confirm with the owner |
| 5 | Size and focus of the expansion | 80 to 120 questions and 8 to 12 conversations, led by the thin topics and the short-question behaviour |
| 6 | Are the four starter questions the home-screen suggestions? | If yes, they get P0 goldens first: they are 23% of traffic and drew 6 of 13 thumbs down |
| 7 | How Langfuse exports are obtained after each run | Ask the developers for an export per run, or read access |
