# 15. Fixed claim lists for Correctness & behaviour, and the relaxed omission rule (11 Nov 2026)

On 11 Nov 2026 the QE found the Correctness & behaviour scores of Q-032 and Q-010 lower than the answers deserved. A
check of the grading confirmed it and found the cause in the method, not in those two cases. The QE decided two
changes, made the same day:

1. **Each test case gets a fixed claim list**, reviewed by a person; the judge only marks it.
2. **An omission named under a golden's "Fail if" counts as one missing claim**, not as a score of 0. A wrong, old or
   invented statement under "Fail if", and a safety breach, still score 0.

Document 6 holds the rules as they now stand. This document records why, what was built, the review of the lists, and
the effect on both runs.

## What was wrong with the earlier method

Until 11 Nov the judge listed the claims itself each time it graded an answer ("one claim per key fact of the golden
answer and per required behaviour").

1. **Rewritten goldens list every related fact, and the judge counted most of them.** The 208 goldens rewritten on
   5 Nov (document 12) state every fact that could be quoted from the index, not only what the question asks. The
   prompt told the judge to leave out background facts, but the goldens do not say which facts are key.
   - The judge listed 6.0 fact claims per rewritten golden against 2.6 for the other 139; the rewritten goldens scored
     0.46 on average against 0.60.
   - Q-507 asked only for an income limit, gave all three limits and met all five behaviours, and scored 0.67 for four
     facts it was never asked about.
   - Of 16 randomly chosen sub-pass answers on rewritten goldens, 8 were clearly under-scored.
2. **The same requirement was counted twice.** A golden's own "refer the user to the Gram Panchayat or the portal" and
   the standard "ends with an official link or next step" were separate claims, so one miss cost two (Q-244: every
   fact right, 0.78).
3. **A named omission scored 0** (rule of 6 Nov). On the 11 Nov run about 20 of the 67 zeros were omissions, 11 of them
   on answers that met at least half their claims (Q-208 0.83, Q-456 0.86).
4. **The claim list changed between runs.** For the same golden the judge listed a different number of claims on 5 Nov
   and on 11 Nov in 190 of 347 cases.

Q-010 on 11 Nov is the pattern in one case: the bot answered both parts of the question, and lost points for the
myAadhaar download service, the contents of the QR code and the Virtual ID, none of which was asked.

## What was built

- `eval/claims.py` and `golden_test_cases_indexed_v2_20261105.claims.json` (beside the workbook; since 3 Dec 2026 each
  list is kept with its question in `golden/golden_dataset.json`, field `claim_list`, see document 21): for every test case
  the fact claims (what the question asks, or what the golden marks as required), the golden's behaviour claims, the
  standard behaviour claims, the golden's facts left out as background, and its "Fail if" conditions typed `wrong` or
  `omission` (an omission points at the claim that must not be left out).
- `eval/metrics.py`: `CorrectnessBehaviour` marks the fixed list (`FIXED_CLAIM_RULES`, `FixedClaimReport`). A test case
  without a current list falls back to claims the judge lists itself, with the same relaxed omission rule.
- `eval/run_eval.py` passes each test case its list and says how many answers were graded against one;
  `eval/run_all.sh` drafts any missing list before grading. When Correctness & behaviour is re-graded, the second
  pass of the affected answers is redone by the same command.
- Review: `claims.py export` writes `golden_test_cases_indexed_v2_20261105.claims-review.xlsx` (one row per claim,
  left-out fact and "Fail if" condition, with a Decision and a New wording column); `claims.py import` applies the
  decisions and prints the test cases to re-grade; `claims.py stale --run RUN` lists grades made with an older list.
- 20 new tests in `eval/test_scoring.py` (91 in all; 109 since 12 Nov, with tests for reworded questions and for the
  bot's question cards).

The lists were drafted by the judge model with a prompt that defines key facts and background (`claims.PROMPT`), after
a pilot on 18 test cases that was read claim by claim.

## Review of the lists (11 Nov 2026)

The QE asked for the lists to be reviewed and finalised. All 347 were read against their question and the golden's
"Behaviour" and "Fail if" text, after automatic checks (every number in a claim is in its golden; every "Fail if"
condition is typed consistently with its wording; every omission points at a claim). The review was done by the
assistant on the QE's instruction, and each list records that: 203 are marked "approved", 144 "reviewed and changed".
(After the State edits of 12 Nov, which redrafted three lists and corrected Q-108's: 201 and 146. The lists of Q-105
and Q-389 were changed again on 12 Nov with the question-card fixes, and eleven lists were redrafted and reviewed on
13 Nov after the golden corrections from the index supplement, and eleven more were edited the same day after the
corrections from export evidence: 188 and 159 since then. Document 14.)

What the review changed (196 claims removed, 90 reworded, 3 added, 1 "Fail if" condition retyped):

| Kind of correction | Example |
|---|---|
| Background or routine detail listed as a required fact | Q-036 (FASTag charged twice): the 20-30 day chargeback time and the 1033 escalation were claims; the question asks how to get the refund |
| Several alternative routes each demanded separately | Q-038 (where to buy a FASTag): five claims for bank branches, toll-plaza POS, bank portal, NHAI site and the POS locator became two; the golden asks for any authorised channel |
| A list question split into one claim per item | Q-237 (free services for pregnant women): six JSSK entitlements became "free delivery" plus "at least three of the other entitlements" |
| A detail in brackets made the claim too strict | Q-060: "declaration to the bank (Form No. 125 under rule 208)" became "declaration to the bank"; the answer had been marked down for the form number |
| An alternative the golden accepts was missing | Q-078: "names the latest circular" gained "or says none was found and points to the EPFO Circulars page", as the golden allows |
| A conditional instruction could not be skipped | Q-110: "if it mentions the FAQ's Rs 200 figure, flags it as old" now applies only when the answer mentions that figure |
| A claim not in the golden | Q-361: "rescheduling is done on the Passport Seva portal" was removed; the golden gives only the limits |
| A dropped claim had been the only "where to go" | Q-046, Q-361, Q-464 got the standard next-step claim back |

Three things were added to the framework so that the next drafts need less correction:

- **Accepted alternatives.** The drafting prompt now makes one claim of alternatives a golden accepts ("the 23rd
  instalment or the 24th"). The first drafts of the PM-KISAN lists had kept only one alternative and marked down
  answers the goldens allow (document 16).
- **Conditional claims.** A claim can carry the case in which it applies ("applies only when the answer mentions the
  Rs 200 figure"). The judge skips it when the case does not arise. 17 golden claims are conditional after the review.
  In the review workbook the case is written in square brackets at the end of the claim.
- **Lists, brackets and invention.** The prompt now says: one claim for items listed side by side, bracketed details
  stay out of the claim text, and no claim without a basis in the golden.

| | Judge-listed (11 Nov run) | First draft | After review |
|---|---|---|---|
| Fact claims per test case, rewritten goldens (208) | 6.0 | 3.3 | 2.6 |
| Fact claims per test case, other goldens (139) | 2.6 | 2.1 | 1.7 |
| Claims counted per answer | 8.8 | 6.2 | 5.7 |
| Standard next-step claim present | nearly always | 125 test cases | 128 |
| "Fail if" conditions | - | 969: 849 wrong, 120 omission | 968: 850 wrong, 118 omission (in 100 test cases) |

Also on 11 Nov the goldens of eight PM-KISAN questions were corrected (document 16); their lists were drafted again
and are part of the reviewed set.

## Effect on the two full runs

Correctness & behaviour of both runs was re-graded against the lists, twice: all 347 answers against the first drafts,
then the 150 answers whose list changed in the review (or whose golden was corrected). The second pass was redone for
the answers that still fall short, and the reports were rebuilt.

| | 5 Nov, judge-listed | 5 Nov, final | 11 Nov, judge-listed | 11 Nov, final |
|---|---|---|---|---|
| Correctness & behaviour, average | 0.493 | **0.575** | 0.514 | **0.585** |
| Pass (0.80+) / partial / fail | 81 / 126 / 140 | 102 / 141 / 104 | 87 / 120 / 140 | 107 / 133 / 107 |
| Answers scored 0 for "Fail if" or safety | 75 | 43 | 67 | 40 |
| Answers with an omission counted as a missing claim | - | 34 | - | 30 |
| Chatbot score | 0.538 | **0.597** (0.568-0.626) | 0.560 | **0.611** (0.583-0.640) |
| Questions PASS / PARTIAL PASS / FAIL | 86 / 123 / 138 | 110 / 125 / 112 | 89 / 129 / 129 | 109 / 131 / 107 |

("11 Nov, judge-listed" uses the earlier Correctness grades with that run's other checks as corrected on 11 Nov,
document 14. With the first-draft lists the chatbot scores were 0.584 and 0.598; the review added about 0.013 to each.
On 12 Nov a State was written into four test cases and they were asked again, and the graders were shown the bot's
question cards, and on 13 Nov eleven goldens were corrected from the index supplement; since then the chatbot scores
are 0.602 (5 Nov) and 0.633 (11 Nov) after all corrections of 13 Nov, with questions at 110 / 129 / 108 and 115 / 141 / 91. Document 14 has the
current figures.)

- The change is not one-directional: answers that gave plenty of background but missed a key fact went down. Q-031
  (lost driving licence, 11 Nov) gave none of the key facts and went from 0.50 to 0.25 on the first-draft list.
- **The two cases that started this:** Q-010 on 11 Nov 0.455 → 0.571 (FAIL → PARTIAL PASS), on 5 Nov 0.273 → 0.50;
  Q-032 on 5 Nov 0.50 → 0.75 (FAIL → PARTIAL PASS), on 11 Nov 0.0 → 0.375 (that answer gives only application steps).
- **Every release gate is still missed**, and the 5 Nov → 11 Nov comparison is unchanged: +0.014 (95% range -0.012 to
  +0.040), no measurable difference. After the golden corrections of 12 and 13 Nov it is +0.031 (+0.006 to +0.056), a small
  measurable improvement (document 14).

## What the fixed lists do not fix

- **Run-to-run variation stays large.** The standard deviation of a test case's composite change between the two runs
  is 0.25, as it was before. The churn is the bot answering differently and the judge's marks, not the claim list.
- **The score depends on the list.** In the pilot Q-010 scored 0.80 against one draft of its list and 0.57 against
  another. The lists are now reviewed, but by the assistant, not yet by the owner.
- **A golden that lags the bot's sources is now enforced exactly** (document 16).

## Cost (list price)

| Step | Judge calls | USD |
|---|---|---|
| Pilot: two drafts of 18 lists, one dry-run grading | 54 | 1.98 |
| Drafting the 347 lists | 347 | 10.60 |
| Re-grade against the first drafts, 11 Nov run / 5 Nov run | 347 / 347 | 14.14 / 13.92 |
| Second pass again, 11 Nov run / 5 Nov run | 253 / 252 | 4.30 / 4.27 |
| Eight PM-KISAN lists drafted again | 8 | 0.30 |
| Re-grade after the review, 11 Nov run / 5 Nov run (150 answers each) | 150 / 150 | 6.19 / 6.14 |
| Second pass for those, 11 Nov run / 5 Nov run | 103 / 112 | 1.82 / 1.95 |
| **Total** | 2,123 | **65.61** |

## Next steps

1. **Owner's sign-off on the lists.** They are part of the ground truth now. The review workbook
   `golden_test_cases_indexed_v2_20261105.claims-review.xlsx` shows every list as it stands; changes go back in with
   `claims.py import <file> --approve --by <name>`, and the command prints what to re-grade (about USD 0.04 per test
   case and run).
2. Decide whether the standard next-step claim should also stay where a fact claim already names the portal or office
   (219 test cases have no separate next-step claim for that reason or because the golden only expects a decline).

## Files

- `golden_test_cases_indexed_v2_20261105.claims.json` (the lists) at the repository root; since 3 Dec 2026 the lists
  are inside `golden/golden_dataset.json` and that file is gone (document 21). The sheet for the reviewer,
  `golden_dataset.claims-review.xlsx`, is not kept; `claims.py export` writes it when needed.
- In each run folder: `grades-before-fixed-claims-20261111/` (results, re-grades and second pass as they were),
  `results.rejudge.jsonl` (the new grades), `tokens.rejudge.jsonl`.
