# 9. QE hand-over: state, gaps, risks, next steps

Written 4 Nov 2026. Update the "Run log" and "Open items" sections as work proceeds.

## State of the repository

- Branch `main`, two commits (28 Oct 2026), remote `github.com/Akhilesh-Chauhan/India.Gov.In-Saathi`. Working tree
  clean except `India.gov.in-architecture.html` (untracked diagram added 4 Nov) and this `docs/` folder.
- Golden set final and signed off (see document 4). Harness complete (documents 5 and 6).
- No evaluation run folders are in the repository; the October runs (`umang-20261016`, `umang-20261016-pilot`,
  `umang-20261019`, `umang-20261019-regrade-*`) and the feature-probe run live only on the original machine.
- Local environment rebuilt on 4 Nov 2026 (document 7 lists what was verified).
- `citizen-guide-indexed-data/` (576 MB, 32,377 files) was added to the workspace on 3 Nov 2026. It is untracked and
  **not in `.gitignore`**; a plain `git add .` would try to commit it. Decide whether to ignore it or store it elsewhere.

## Run log

| Date | Run | Bot build | Scope | Headline | Where |
|---|---|---|---|---|---|
| 16 Oct 2026 | umang-20261016 (+ -pilot) | UAT, 16 Oct | all questions and conversations, judged | Release criteria not met: unanswered questions the biggest gap, outdated facts (Tatkaal passport fee Rs 2,000 vs 2,500; Aadhaar biometric fee Rs 100 vs 125; Ni-kshay Poshan Rs 500 vs 1,000), missing next steps | not in repo |
| 19 Oct 2026 | umang-20261019 (re-check of 16 Oct) | UAT, 19 Oct | all re-asked; changed answers re-graded; checklist grading | Answers unstable day to day; new defects: internal planning notes leaked to users ("Output language is English per target_language..."), one answer began mid-sentence | not in repo |
| 27-28 Oct 2026 | golden-20261027 | n/a | golden check of all 526 test cases | 2,732 facts tied to official pages; 283 answers rewritten; owner approved all | `runs/golden-20261027/` |
| 5 Nov 2026 | indexed-v2-test-20261105 | UAT, 5 Nov | 10 queries from the v2 workbook (6 rewritten, 3 grounded, 1 behaviour-only), judged with in.anthropic.claude-opus-5 | Pipeline works end to end (29 judge calls, ~USD 1.98, 0 errors). Correctness failed 10/10, mostly genuine: no official next step or link at the end, wrong form set for family pension (Q-101), success story instead of NCH channels (Q-203), Hinglish answered in English (Q-006), fake 'PM Free Laptop Yojana' treated as a State scheme (Q-354), stale instalment count plus a blog citation (Q-422). Suggested links are unrelated sites in alphabetical registry order. Harness gaps to decide before the full run: free-text clarify fields, judge not shown citation-card details, live fetch vs indexed text | `runs/indexed-v2-test-20261105/` |
| 5 Nov 2026 | indexed-v2-recheck-20261105 | same 9 answers + Q-354 re-asked | the 10 test queries re-graded after the three harness fixes (State clarify / State in query, source cards to judges, content from index or API) | Figures-on-cited-pages false failures 3 -> 0; Q-323 citations now pass on the myScheme record; judges now cite the cards; Correctness still 10/10 FAIL, now for the bot's own reasons. Q-354 with 'main Bihar se hoon' denies the Central scheme but invents a Bihar laptop scheme. Live test: the bot accepts {'key': 'state', 'answer': 'Bihar'}. A UMANG gap (service text only in the citation snippet) was fixed and re-checked on Q-369. Self-test 8/9 as before (moved UIDAI URL) | `runs/indexed-v2-recheck-20261105/`, `-recheck-q369/` |
| 5 Nov 2026 | indexed-v2-full-20261105 | UAT, 5 Nov | v2 workbook: 347 queries + 13 conversations (38 turns), judged | Collection: 268 answered, 59 no_answer, 20 'blocked' (the bot's canned guardrail replies for politics, medical/legal advice, emergencies, out-of-role requests); median latency about 9 s. 10 queries stopped at 'which State?' and 2 timed out: per the owner's rule a State was written into those 10 queries (query_edits.json; Uttar Pradesh / Madhya Pradesh for the fake-scheme tests Q-355 / Q-392 because the bot's data has no such State scheme there) and all 12 were re-asked. Judged: every gate missed; accuracy P0 3.5%, P1/P2 9.0%; facts right (ignoring guardrail-only failures) P0 13.3%, P1/P2 23.5%; top causes no official next step (259), required fact missing (206), outdated facts picked from the index (53 rows); conversations 0/13; latency p50 8.0 s / p95 14.2 s; cost USD 73.76. Details in document 13 | `runs/indexed-v2-full-20261105/` |
| 11 Nov 2026 | indexed-v2-full-20261111 | UAT, updated build announced by the owner on 11 Nov | v2 workbook: 347 queries + 13 conversations, `run_all.sh`, judged by global.anthropic.claude-opus-5-5; Correctness re-graded against fixed, reviewed claim lists (both runs, document 15) | Chatbot score 0.633 (0.605-0.660) vs 0.602 on 5 Nov under the same method: a small measurable improvement (paired +0.031, +0.006 to +0.056; no measurable change before the golden corrections of 13 Nov); questions PASS 115 / PARTIAL 141 / FAIL 91 (5 Nov: 110 / 129 / 108); every gate missed. 'Could not find' 59 -> 42 but only 4 of the 35 newly answered pass; slower (p50 9.4 s, p95 18.4 s); source genuineness 0.87 -> 0.95; recall 26 -> 25 of 44; citation support 0.65 -> 0.65; figures not on cited pages 6 -> 13; language gap 7.8 -> 5.2 points. Eleven goldens and one conversation turn corrected on 13 Nov from the index supplement (PM-KISAN 24th instalment, EPF partial withdrawals, PMAY-U extension; document 14). Four test cases where the bot asked for the user's State were given a State and asked again on 12 Nov (Q-109, Q-187, Q-189, MT-17). Seven test cases where the bot asked a question on a card were corrected on the evaluation side on 12 Nov (reply rule, card shown to the graders; Q-075, Q-105, Q-282, Q-389 asked again; document 14). 15 bot errors on the first attempt at one user (UPSTREAM_UNAVAILABLE, TIMEOUT, 504), all answered on the retry. First graded without the index export (folder had been removed): restored, rule checks re-scored, Citation support graded again on the indexed copies. The bot now cites 69 pages outside the 3 Nov export (document 16). Cost USD 66.90 for the run + 47.85 citation re-grade + 65.61 claim lists, review and correctness re-grades. Details in documents 14 to 16 | `runs/indexed-v2-full-20261111/` |
| 13 Nov 2026 | indexed-v2-full-20261113 | UAT, the build in place on 13 Nov 20:30 IST (the QE said the bot had been updated) | v2 workbook: 347 queries + 13 conversations, `run_all.sh` then `run_all.sh --finish`, judged by Claude Opus 5.5 (365 checks through global.anthropic.claude-opus-5-5 in ap-south-1, 757 through us.anthropic.claude-opus-5-5 in us-east-1 after Bedrock's 503 fault) | Chatbot score 0.700 (0.673-0.727) against 0.633 on 11 Nov; paired +0.067 (+0.043 to +0.091), a clear improvement (figures after the framework answered three State cards on 14 Nov, QE decision; 0.696 before). Questions 159 PASS / 126 PARTIAL PASS / 62 FAIL; conversations 3 PARTIAL PASS / 10 FAIL. `no_answer` 42 → 17, wrong-fact answers 65 → 40, unrelated suggested links gone; language gap on the accuracy gate 5.2 → 10.5 points; every gate still missed. No bot error, no cached answer. USD 74.30. | document 17; `runs/indexed-v2-full-20261113/` |

(Headlines for the October runs come from the narrative hard-coded in `findings_page.py` and `recheck.py`; the numbers
themselves are in the run folders on the original machine.)

## Known gaps and risks

### Golden set

1. **Date-sensitive facts age quickly.** PM-KISAN instalments, DA/DR, NSP and exam deadlines, quarterly small-savings
   rates, MSP, EPF rate, weather bulletins. Re-check before every run (Workflow A); 38 answers in
   `golden_verified.json` were flagged `recheck` and the Read Me lists RE-VERIFY rows.
2. **Three kept answers have figures no fact covers** (`golden_check.py status`): Q-067 (31), Q-092 (12, 26),
   Q-380 (30). Q-380's 30-minute session rule comes from the concept note, which has no public page; the other two
   should be looked at once.
3. **28 manual facts in 18 test cases** (myAadhaar screens behind login/HTTP 500, sites that were down) were approved
   by the owner without machine evidence. Re-try them when those sites are reachable.
4. **Snapshots are not in git** (730 MB). Without them, the evidence hashes cannot be re-verified locally; ask the
   owner for the archive before disputing any quote.
5. **Behaviour-only goldens** (24) and discovery questions with "Acceptable examples" give the judge latitude; expect
   grader disagreement to concentrate there.
6. **State rows** accept two outcomes (a cited answer from a crawled State portal, or a G12 "named not refused"
   reply) because concept note 6.2 excludes State content while State portals are in fact ingested.
7. **Q-318 is Marathi** (not a launch language): it tests the out-of-language behaviour, not Marathi support.

### Harness

8. **`selftest.py` depends on live official URLs.** On 4 Nov 2026 the UIDAI fee PDF at
   `uidai.gov.in/images/Aadhaar_Enrolment__and__Update__-__English.pdf` returned HTTP 503, so the "invented figure"
   check came back NA and the self-test printed FAILED although the harness logic is fine. The current fee sheet is at
   `backend.uidai.gov.in/get/files/media/document/2026-09/Aadhaar_Enrolment__and__Update__-__English.pdf`. Fix: update
   `UIDAI_FEES` in `selftest.py` (and consider serving the planted pages from the fake server so the self-test is
   fully offline).
9. **Judge-vs-human agreement (9.3.4) has not been measured.** The findings page itself says so. Until a spot-check
   reaches 90%, human grading is the release criterion. The tooling exists (`findings_sheet.py --spot-check`, then
   `findings_sheet.py --agreement`; rewritten on 8 Dec 2026, document 6 "Reviewer agreement").
10. **Checklist grading is a separate human/agent step**, not automated in `run_eval.py`; statuses in the shared
    reports depend on graders following `checklist_grader.md` consistently (the `checklist_next_step.py` tool exists
    because the "next step" item was read differently across batches).
11. **Cost is estimated at Anthropic list prices** (`judge.LIST_PRICES`) unless `JUDGE_PRICE_IN/OUT` are set. Bedrock
    bills differently. A full judged run with Opus was estimated at USD 100-150; the October budget was USD 200.
12. **Freshness runs only for rows whose Golden-fact status contains "Verified" or "Partly"** (485 of 509 after the
    apply). Response flow runs for 145 rows; Source recall for 48. Rows with Source availability "Bot registry" (7)
    or "n/a" (18) are not required to show a source.
13. **Matching by query text** makes the harness robust to ID shifts but assumes query texts are unique in the
    workbook (they are today).
14. **Figures rule is lexical.** It skips years and user-typed numbers and compares digits only; a figure written in
    words on the page ("two thousand") would be a false FAIL, and a wrong figure that happens to appear elsewhere on a
    long cited page would be a false PASS. The judge's Citation support is the semantic complement.
15. **JavaScript-only pages return NA** for figure and citation checks ("check manually"). The golden check renders
    with Chrome, but `pages.get_page` used by the evaluation does not; a Playwright fallback there would reduce NAs.
16. **Hard-coded narrative in `findings_page.py`** (example IDs Q-022, Q-339, Q-006, Q-358, Q-088; stale-value regexes
    for Q-022/Q-002/Q-238; "what to fix first" text) was written for the October runs. The script warns when an example
    no longer fits its group, but the prose must be reviewed for each new run.
17. **Guardrails that need developer help** cannot be judged from outside: G04 (both dates in the API), G06
    (correction queue), G10 (masking in logs), G13 (MCC mode switch), G15 (planted injection page).
18. **Fixed 13 Nov 2026: the retry after failed judge calls judged good grades again.** `run_eval.py --retry-errors`
    took every test case with a failed check and every check type that had failed anywhere, and judged all of those
    combinations. On 13 Nov Bedrock answered "503 - unable to process your request" for 749 of 1,114 checks of the
    full run; the retry then started all 1,114 again, into the same fault. Now it judges exactly the failed
    (test case, check) pairs; the judge model is tested before every judged pass and the pass waits while it does
    not answer (`JUDGE_WAIT_MIN`, default 120 minutes); still down then, `run_all.sh` stops before the second pass
    and the reports, and `./run_all.sh RUN --finish` completes the run later (document 7, Workflow B). Not covered:
    a fault that starts in the middle of a pass still fails the rest of that pass (those checks are picked up by
    the retry), and `facts_split.py` does not test the judge first.

### Bedrock access (checked 4 Nov 2026)

22. **Only the `in.*` India inference profiles are usable with the current credentials.** `test_judge.py` succeeded
    with `in.anthropic.claude-opus-5` and `in.anthropic.claude-sonnet-5`; every `global.anthropic.*` profile (Opus 5.5,
    Opus 5, Sonnet 5.5, Haiku 5.5) returned HTTP 403 "explicit deny in a service control policy". `eval/.env` now sets
    `JUDGE_MODEL=in.anthropic.claude-opus-5` and `JUDGE_FALLBACK_MODEL=in.anthropic.claude-sonnet-5`. Consequences:
    the next run is graded by Claude Opus 5, not the Opus 5.5 used in October (comparability note for reports);
    list price is USD 5 / 25 per million tokens instead of 4 / 20, so expect roughly 25% higher grading cost for the
    same token volume; `judge.py` already handles `in.*` profiles rejecting `output_config.format` by embedding the
    JSON schema in the prompt. The report scripts label the judge from `JUDGE_MODEL` (`recheck.judge_name()`), so
    they will read "Claude Opus 5" automatically; the hard-coded "Claude Opus 5.5" strings in `findings_page.py`
    (pass-rule text) and `split_cost.py` (price comment) need a manual edit.

### What the index export shows (4 Nov 2026, document 10)

23. **Over a third of the golden set cannot be grounded in the bot's index.** 187 of 526 test cases (59 of them P0) have
    none of their verified source pages in the 3 Nov 2026 export; only 75 have every verified fact present in indexed
    text. Expect "could not find" or ungrounded answers on those regardless of model quality; they are content and
    crawl gaps, not retrieval failures.
24. **Specific content gaps with direct golden impact:** the UIDAI fee table (Rs 75 demographic / Rs 125 biometric,
    "If done separately") and the MBU fee-waiver OM appear nowhere in the export; the English UIDAI pages the golden
    check quoted exist only as older copies under `/hi/` URLs. PIB has 13 press releases indexed against 179 golden PIB
    URL mentions (MSP, DA, EPF rate). myScheme has 10 scheme pages. backend.uidai.gov.in, static.pib.gov.in,
    ir.indianrailways.gov.in and myaadhaar.uidai.gov.in are not crawled at all.
25. **Freshness cards cannot be filled from the index for most pages:** `lastUpdated` exists on 15% of pages and on
    none of the pmkisan, myscheme, pib, nfsa, nsiindia, cybercrime, rtionline, pmay-urban or esic pages.
26. **Index age vs golden check:** pages were crawled 6-30 Oct 2026; the golden check read live pages on 27-28 Oct.
    Values that changed in October (for example the 1 Oct 2026 UIDAI waiver extension) are current in the golden and
    absent or stale in the index.
27. **31,125 chunks (11%) are not tracked in the crawl state** (no `embeddingStatus`); 13 URLs are indexed twice; the
    same PDF is indexed under two URL spellings. Ask the developers what these mean for retrieval.
28. The index has grown since the 14 Oct CSV and 16 Oct registry (726 sites with pages, 1,015 configured; 109 sites not
    in the registry snapshot). `eval/bot_sources.json` should be refreshed (`validate_features.py` does this) before the
    next run so Source genuineness does not flag new official sites as "not in registry".

### The index-grounded dataset (4 Nov 2026, document 11)

29. **Only 139 of 509 queries and 1 of 17 scenarios are fully grounded in what the bot can read** (the index export
    plus the myScheme search and UMANG all-services APIs) or test behaviour only. Grading every verified fact's evidence
    quote gives: 116 test cases fully grounded, 24 behaviour only, 2 blocked by a manual fact, 220 partially grounded,
    164 not grounded. 1,527 of 2,689 quoted facts are in neither source; 1,022 of those are on pages the crawler did not
    take from sites it did crawl. The filtered workbook is `golden_test_cases_indexed_20261104.xlsx`.
30. **The kept set is skewed:** 28 of its 115 grounded queries are the developer-seed rows, 24 are behaviour tests and
    23 are UMANG/myScheme hand-off rows; identity documents keep 4 of 46 rows, banking 2 of 34, housing 1 of 14. 19 of
    the 48 DB/API rows stay out because the myScheme search API carries only summary fields (no eligibility detail,
    documents, amounts or last-updated date) and the UMANG API has no home-page counts or self-description.
30a. **The API facts were graded by hand** (69 of 73, `docs/data/api_manual_verdicts.json`), because the golden
    quotes came from the web pages and the API records word things differently. Four verdicts deserve a second reader:
    Q-379, Q-402, Q-376, Q-377 (document 11, review notes). The API keys the owner shared are in `eval/.env` only.
31. **683 of the 726 indexed sites have no query in the new dataset** (43 used; 123 appear in any golden evidence
    URL at all). The index is far broader than the golden set, and the golden set is far deeper than the index on
    the sites that matter to citizens (UIDAI, PIB, Income Tax, India Post).
32. **80 partially grounded cases are one missing fact away** from being fully grounded. Trimming those expected
    answers would roughly double the dataset but changes signed-off goldens. 22 expected answers list "acceptable
    examples (any one of these)"; the grading honours that rule, which is what lets 9 list questions stay in.

### The rewritten cases (5 Nov 2026, document 12)

33. **All 220 partially grounded cases were rewritten so every claim is grounded** (208 queries, 12 scenarios, 1,358
    facts with verbatim quotes; 771 of the 1,277 query facts are new). Most "missing" facts were on other indexed pages,
    so only 10 questions changed. The v2 workbook `golden_test_cases_indexed_v2_20261105.xlsx` has 347 queries and 13
    scenarios over 108 index sites. The rewrites are the QE's work: the owner must sign off before results on them
    count as golden results.
34. **The index keeps stale values the bot can repeat** (Haryana pension Rs 1,800 of 2017, NFSA Rs 3/2/1, FASTag pass
    Rs 3,000, older EPF para 68K, EDLI 2021 values). The rewrites state them as "the indexed page gives ..." and the
    Behaviour requires the caveat, so these cases test whether the bot presents old text as current.

### The 10-query test run on the v2 workbook (5 Nov 2026)

35. **Suggested links are unrelated to the question.** On 8 of 9 answers the bot's suggested links were sites such as
    112.gov.in, 8cpc.gov.in and aaccc.gov.in (FASTag and consumer-refund answers) or agmarknet, depwd, eshram: they look
    like the first entries of the source registry in alphabetical order, not links chosen for the question. The judge
    then finds no fitting "official next step" (G07).
36. **An unofficial blog is in the bot's index.** `citizen-guide-indexed-data/mylpg-in/` holds 15 WordPress pages
    ("Scheme Archives - MYLPG", "PM Kisan 24th Installment Date 2026 Important New Update") filed under the name
    "MyLPG (PAHAL DBT subsidy)". Q-422 cited one for the PM-Kisan instalment date; the rule check passed it because the
    domain is in the bot's registry. Raise with the developers.
37. **Harness gaps found** (decide before the full run): (a) `saathi.resolve_clarify` only taps chip options, so a
    free-text clarify field such as "State" stays unanswered (Q-354); (b) the judges see the cited URLs but not the
    citation cards' site name, fetch time and last-updated date, so "no source card" failures in Response flow are partly
    an artefact (same as in October); (c) Figures on cited pages and Citation support read the live page, which can
    differ from the indexed text (Q-165's WhatsApp number is on the indexed agriwelfare page; myScheme pages are
    JavaScript-only, so Q-323's Rs 3,000 shows as unsupported); (d) 112.gov.in timed out from this machine.
38. **Cost:** about USD 0.20 per query at list price, four fifths of it the Citation support check. A full v2 run (347
    queries, 13 scenarios) should cost roughly USD 70 to 80.

### Documentation drift

18. `eval/README.md` is partly stale: it names `../golden_test_cases_phase1.xlsx` as the golden source (config now
    defaults to the final workbook), "120 demo questions", "11 multi-turn scenarios" and "445 rows" (now 169 P0, 17
    scenarios, 509 rows), `cd golden-tests/eval` (old folder name) and judge default `anthropic.claude-opus-5-5`
    (config uses `global.anthropic.claude-opus-5-5`). The top-level `README.md` is current.
19. `GATES.md` records absolute paths from the original machine (`/home/user/NeGD/India.gov.in/golden-tests/eval`).
20. The architecture HTML mentions `scripts/own_scraper.py` and `mvp-llms-full-output/` which are not in this repo.

### Security

21. `eval/.env` holds live AWS keys and the UAT web login. It is gitignored; keep it that way and rotate the keys if
    the file is ever shared. `.env.example` now lists the web-login keys as commented placeholders.

## Suggested next steps (in order)

1. Fix the self-test URL (item 8) and re-run `eval/selftest.py` until it passes, so the environment check is trustworthy.
2. Bedrock access confirmed on 4 Nov 2026 (item 22). Still to do: set `JUDGE_PRICE_IN/OUT` to the account's Bedrock rate card.
3. Re-check the date-sensitive expected answers (Workflow A) and apply to a new final workbook.
4. Smoke-collect 20-25 P0 questions against the current bot build; run `summarize_run.py` and `validate_features.py`
   to see whether the October defects (planning-note leaks, mid-sentence starts, unanswered rate) persist.
5. Full collection, judged grading within budget, facts split, unanswered split, checklist grading, reports.
6. Run the reviewer spot-check and measure judge-vs-human agreement (item 9).
7. Refresh `eval/README.md` (item 18) and the findings-page narrative (item 16) for the new run.
8. Consider: Playwright fallback in `pages.get_page` (item 15); a fully offline self-test (item 8); a unit test for
   `metrics.py` rules using the planted cases from `selftest.py` without network.
9. Share the index-gap findings (items 23-26, `docs/data/`) with the developers before the next run, so the run
   measures the bot rather than re-discovering known content gaps; re-run `docs/scripts/` on the next export.
10. Decide with the owner and developers on the index-grounded dataset (items 29-32): whether a myScheme scheme-detail
    endpoint exists (it would re-ground the remaining DB/API rows), whether to trim the 80 one-fact-away cases, a second
    reader for the four flagged API verdicts, and whether the next run uses `golden_test_cases_indexed_20261104.xlsx`
    (`GOLDEN_WORKBOOK=`) or the full set with the grounding column as a filter.

## Open items

- [x] selftest.py UIDAI URL updated (passes 9 of 9 on 9 and 11 Nov 2026; it reads live official pages and says so when one is down)
- [x] Bedrock access confirmed on this machine (4 Nov 2026, `in.anthropic.claude-opus-5`; `global.*` profiles denied by SCP)
- [ ] New AWS access key in `eval/.env`. On 5 Nov 2026 at 16:48 IST the key rejected every call ("security token
      invalid" on STS and on Bedrock, for both `in.*` judge profiles), although its last judge call succeeded at
      13:54 the same day and `.env` had not changed since 4 Nov. The key was probably deactivated or rotated on the
      AWS side. No grading is possible until it is replaced.
- [ ] `JUDGE_PRICE_IN/OUT` set to the real Bedrock rate card
- [ ] Hard-coded "Claude Opus 5.5" strings in findings_page.py / split_cost.py updated for the new judge
- [ ] Date-sensitive goldens re-checked (new golden run)
- [x] Next evaluation run collected and graded (11 Nov 2026, updated bot: `indexed-v2-full-20261111`, document 14)
- [ ] Judge-vs-human agreement measured
- [ ] eval/README.md refreshed
- [ ] Decision on `citizen-guide-indexed-data/` in git (ignore or move)
- [ ] Index-gap findings shared with the developers; answers to document 10's open questions recorded
- [x] Index-grounded dataset built (4 Nov 2026): `golden_test_cases_indexed_20261104.xlsx`, document 11
- [x] UMANG/myScheme API snapshots taken and API facts hand-reviewed (4 Nov 2026)
- [ ] Owner decision on the remaining DB/API rows (scheme-detail endpoint?), the 80 one-fact-away cases and the four flagged API verdicts
- [x] 220 partially grounded cases rewritten and verified; v2 workbook built (5 Nov 2026)
- [x] Owner sign-off on the 220 rewrites (5 Nov 2026; `docs/data/rewrites/signoff.json`); Q-323 corrected after the test run
- [x] Not-grounded queries and 4 scenarios: owner decided to keep them out of scope for now (5 Nov 2026)
- [x] 10-query test run and re-check after the harness fixes (5 Nov 2026)
- [x] Full evaluation run on the v2 workbook: `indexed-v2-full-20261105` (5 Nov 2026, document 13)
- [x] Ground truth corrected for fixed guardrail replies (6 Nov 2026; owner ruling on Q-351/Q-359; document 13 update)
- [x] Partial-credit scoring for Source genuineness, Source recall, Correctness & behaviour, Response flow and
      Conversation flow (pass 0.80, partial from 0.50; 6 Nov 2026, documents 6 and 13); rule-based checks and
      conversations re-scored from saved data
- [x] Re-graded Correctness & behaviour and Response flow with the claim and step prompts (9 Nov 2026, new AWS key;
      judge `global.anthropic.claude-opus-5-5` by QE choice, not mentioned in the reports; 457 calls, USD 17.42).
      Statuses now PASS 44, PARTIAL PASS 102, FAIL 201 questions (+13 conversations fail); the 8 hand-set grades were
      confirmed by the judge. Fixed guardrail replies made NA on Response flow (owner ruling of 6 Nov; Q-258). Document 13
- [x] Composite score per test case decides its status (QE, weight set "Facts + freshness safe": correctness 52,
      freshness 21, citations 8, response flow 6, figures 5, source links 5, source recall 3; personal data a gate;
      9 Nov 2026, weights in `eval/composite_weights.json`). 5 Nov run, questions: PASS 86, PARTIAL PASS 123, FAIL 138
      (earlier rule 44 / 102 / 201). Q-463 now passes with no source link (correctness outweighs it); decide whether a
      linkless answer may pass. Documents 6 and 13
- [x] Chatbot score across all test cases: the average composite of all test cases, each counting once, with its 95%
      range, median and segments (QE, 9 Nov 2026). 5 Nov run: 0.54 (0.51-0.57) from 360 test cases. Documents 6 and 13
- [x] Evaluation, scoring and reporting folded into the framework so it runs without help (9 Nov 2026): `eval/run_all.sh`
      (collect -> grade -> second pass -> reports, with retries), `eval/recalc.py` (no recalc script borrowed from outside
      the repository), the v2 workbook as the default, the findings page's default wording taken from the run's data.
      Verified with a live 8-case run (USD 1.32) and an identical rebuild of the 5 Nov reports; temporary files of the
      sessions removed. Document 7, "Verification performed on 9 Nov 2026"
- [ ] Set a release target for the chatbot score once the owner decides (reported without one for now; for example
      "average 0.80 or more with the lower 95% limit at least 0.77", in the style of the concept note's gates)
- [x] Source recall, Response flow and Conversation flow made release gates (pass 0.80, partial from 0.50, below 0.50
      fails the test case; QE, 6 Nov 2026); omission named in "Fail if" scores 0 (confirmed)
- [x] Official = in the ground-truth evidence, indexed data or APIs (mylpg.in stays official); a look-alike or
      unofficial link does not fail a test case on its own (QE, 6 Nov 2026)
- [x] Source recall credited in full when the facts are right from other official pages it cited (QE, 6 Nov 2026;
      nine answers on the 5 Nov run)
- [x] `eval/selftest.py`: update the moved UIDAI fee-sheet URL (9 of 9 pass since 9 Nov 2026)
- [ ] Findings 1-4 of document 13 shared with the developers
- [ ] Shareable reports built for the v2 run (findings page text updated)
- [ ] Judge-vs-human spot-check and review of the 53 golden-review candidates
- [ ] `golden_test_cases_indexed_20261104.xlsx`, `golden_test_cases_indexed_v2_20261105.xlsx` and `docs/` committed (all untracked)
- [x] Figures on cited pages reads the pages behind the numbered citations, not the suggested-link buttons (11 Nov 2026;
      documents 6 and 14)
- [x] Fixed claim list per test case for Correctness & behaviour, and an omission named under "Fail if" counted as one
      missing claim instead of 0 (QE, 11 Nov 2026; replaces "omission named in 'Fail if' scores 0" above):
      `eval/claims.py`, 347 lists drafted, both full runs re-graded (documents 6 and 15)
- [x] Claim lists reviewed and finalised (11 Nov 2026, by the assistant on the QE's instruction): 203 approved as
      drafted, 144 changed (196 claims removed, 90 reworded); conditional claims and accepted alternatives added to the
      framework; both runs re-graded for the 150 affected answers. Final chatbot score: 5 Nov 0.597, 11 Nov 0.611
      (document 15; 0.602 and 0.633 after the State edits and question-card fixes of 12 Nov and the golden corrections of 13 Nov, document 14)
- [ ] **Owner's sign-off on the claim lists** (review sheet `golden_test_cases_indexed_v2_20261105.claims-review.xlsx`,
      written by `eval/claims.py export`) and on the
      eight PM-KISAN goldens corrected on 11 Nov (marked "pending owner sign-off" in the workbook; document 16)
- [x] The bot's question cards (12 Nov 2026, QE): the framework no longer taps the first option of a card; it replies
      with what the test case gives its user (new workbook column "If the bot asks: the user's reply"), else "not
      sure", and scores the card itself where the question is the expected answer. The Correctness, Response flow and
      Conversation graders, the second pass and the reports show the card and the reply. A reply that is a question
      needs no source link. Q-105's question names the pension type. Both runs re-graded for the affected test cases
      (documents 5, 6 and 14)
- [ ] **Owner's sign-off on the 12 Nov edits:** the State in Q-109, Q-187, Q-189 and MT-17; the new reply column
      (Q-081, Q-105, Q-389, Q-457); the pension type in Q-105's question; the claim lists of Q-105 and Q-389
- [ ] Findings 6 to 8 of document 14 shared with the developers (a cached clarifying question that loses its card;
      cards that come and go between asks; cards that ask the wrong thing)
- [x] Index export restored after it was found removed from the repository folder (11 Nov 2026); the framework now
      refuses to grade without it (`config.require_bot_content`); Source genuineness, Source recall and Figures
      re-scored for the 11 Nov run (document 14)
- [x] Citation support of the 11 Nov run re-graded on the indexed copies (11 Nov 2026, QE decision; 327 calls,
      USD 47.85; average 0.583 -> 0.645; document 14)
- [x] Our copy of the index supplemented with the passages the developers quoted from their current index
      (13 Nov 2026, on the QE's instruction): 6 pages, 7 excerpts for Q-076, Q-248 and Q-424 in
      `data/index_supplement/20261113/`; five pages confirmed on the official site; the framework reads the
      supplement with the export; no existing grade changed (documents 10 and 16)
- [x] Goldens corrected from the index supplement (13 Nov 2026, QE decision, live-page sentences of supplement pages
      allowed): the eight PM-KISAN latest-instalment goldens (24th expected, 23rd out of date), Q-075, Q-076, turn 2 of
      MT-14, Q-248; eleven claim lists redrafted and reviewed; both runs re-graded for them (document 14)
- [x] Goldens the developers questioned, checked again against the export (13 Nov 2026): eight corrected (Q-025
      partly, Q-038, Q-098, Q-140, Q-361, Q-465, Q-489, Q-504), the conditions of Q-045, Q-018 and Q-409 narrowed;
      Q-008, Q-085, Q-417 and Q-486 left as they are because the index settles them the golden's way (the QE found the
      UIDAI memorandum for Q-008); both runs re-graded (document 14)
- [ ] **Owner's sign-off on the corrections of 13 Nov** (marked "correction of 13 Nov 2026 (index supplement) pending
      owner sign-off" or "(export evidence) pending owner sign-off" in the workbook)
- [ ] Decide on the two prompt changes the developers' report leads to: the date the bot was asked in the judge
      prompts (with date-neutral wording of about ten NSP goldens), and a link on a source card counting when the
      text points to that portal
- [x] Full run on the bot build of 13 Nov 2026 (document 17): chatbot score 0.700 against 0.633 on 11 Nov
- [x] Three replies of the 13 Nov run ended on a State card (Q-028, Q-204, Q-366). QE decision of 14 Nov 2026: the
      framework answers every card and the bot is graded on the answer that follows. A State nobody named is the
      stand-in State `USER_STATE` ("Uttar Pradesh"); the three were asked again and graded (document 17, section
      "Cards answered by the framework"). Only a "(no reply)" test case (Q-389) keeps its card as the scored reply;
      conversations are unchanged (the next scripted turn is the reply).
- [ ] The stand-in State is one State for every test case. If answers should be checked for more than one State, set
      the State per test case in the workbook column "If the bot asks: the user's reply".
- [x] Fresh index export received from the developers and put in place (18 Nov 2026); every golden checked against
      it and 39 test cases re-grounded or corrected; claim lists current again (document 18)
- [ ] **Owner's sign-off on the 39 goldens changed on 18 Nov 2026** (marked "change of 18 Nov 2026 (index export of
      18 Nov 2026) pending owner sign-off") and on the 20 claim lists drafted that day
- [ ] QE decision after the index refresh: grade the 39 changed test cases again on the 13 Nov answers, or wait for
      a fresh run (document 18, "Earlier runs"); and the five judgement calls listed there
- [ ] Developers: UIDAI pages lost FAQ content in the re-crawl; the 18 Nov export has no page order; a stale copy of
      the PM-KISAN home page is indexed (document 18)
- [ ] Judge route: `eval/.env` points at `us.anthropic.claude-opus-5-5` in us-east-1 since the Bedrock fault of
      13 Nov (same model as before). QE to decide whether to go back to the Mumbai route when it answers again.
- [ ] Before a golden is changed because "the bot's fact is on an indexed page", also search the index for a document
      that settles which value is current (memorandums, notices, a second document with an example): the check that
      kept Q-008, Q-085 and Q-417 as they are
- [ ] **Fresh index export from the developers.** The updated bot cites 69 pages outside the 3 Nov export and its
      cards carry fetch dates of 11 Nov; the note with the evidence is document 16. QE decision (11 Nov 2026): until
      then the knowledge source stays the 3 Nov export plus the scheme API (myScheme) and the service API (UMANG)
- [x] PM-KISAN latest-instalment goldens (Q-153, Q-154, Q-155, Q-362, Q-422 to Q-425): the 24th instalment's announced
      release of 30 Oct 2026 is in the export on three official news pages, so it was put back into the goldens with
      evidence quotes; either instalment is accepted (11 Nov 2026, QE's rule; document 16)
- [ ] Share the 11 Nov findings with the developers: upstream errors at one user (4.3%), latency p95 18.4 s, newly
      answered questions mostly not good enough, figures not on cited pages, unrelated suggested-link buttons (document 14)
- [ ] Repeat run on an unchanged build to measure run-to-run variation (a test case's composite moved by 0.25 SD
      between the 5 and 11 Nov runs, on the same claim lists), so a single changed test case can be told apart from noise
- [x] Working material of building the v2 test set (`docs/data/` other than the API snapshots, `docs/scripts/`
      other than `fetch_api_snapshots.py`) and the 5 Nov report copies were deleted by the QE on purpose (confirmed
      11 Nov 2026); documents 10 to 12 still name those files as the record of how the set was built
- [x] Grading saved answers again is safe and one command (12 Nov 2026): `run_all.sh NEW --answers-from RUN` copies a
      run's answers and never asks the bot; a full re-grade in the same folder now also sets the earlier second-pass
      records aside (document 7, "What reproduces")
- [ ] Measure the judge's repeatability: grade the same saved answers twice (`--answers-from`, about USD 67 for a full
      run or a sample with fewer test cases) and compare. Until then a re-graded score is "close to", not "equal to",
      the earlier one
- [x] State written into four test cases where the bot asked for it with a State card (12 Nov 2026, QE, by the owner's
      rule of 5 Nov): Q-109 Rajasthan, Q-187 Punjab, Q-189 Jharkhand, MT-17 turn 1 Uttar Pradesh. Asked again with the new
      `collect.py --changed`; Q-109 and Q-187 now pass, Q-189 is a partial pass, MT-17 passes 1 of 3 turns and the bot
      remembers the State in turn 3. The 5 Nov run keeps its answers to the earlier wording (document 14)
- [x] *(The folders `website-content-testing/` and `release-notes/` named in the next items were removed from the
      workspace on 19 Nov 2026 on the QE's instruction, as one-off work not needed for the evaluation.
      `website-content-testing/` came back for the test of 29 Nov and has been outside the repository since 1 Dec 2026,
      in the workspace folder `2-functional-testing-and-release/`.)*
- [x] Website content test of the bot's site "Namaste Bharat" (`web.umang.gov.in/citizenbot/en/` and `/hi/`, UAT;
      13 Nov 2026, with Playwright MCP): wording, pictures and the text inside pictures of every page, in English and
      Hindi. Defect sheet `website-content-testing/Namaste-Bharat-website-content-defects-20261113.xlsx` with
      screenshots in `website-content-testing/evidence/`: 44 defects (13 high, 12 medium, 19 low), 5 points to confirm
      with the owner, 4 observations
- [x] First re-test of the website content defects (14 Nov 2026, with Playwright MCP, after the site was updated on
      14 Nov): the 25 defects the team tracks in `website-content-testing/Defect_Report_Namaste-Bharat_UAT_2026-11-13 -
      Sheet2.csv` (bug id = WC number + 16). Result in the `.xlsx` of the same name (QA status, QA remark, screenshot
      links; evidence in `website-content-testing/retest-evidence-20261114/`): 19 fixed, 4 partly fixed (bugs 19, 46,
      54, 58), 2 not fixed (bug 45: the bot still calls itself "Citizen Guide"; bug 52: English install file missing,
      Hindi start address "Access Denied"). The pages Official sources, Accessibility statement and Licences and credits
      were taken down, which closes six of the 19
- [ ] Website content defects: the other 19 of the 44 (not in the team's sheet) are not re-tested yet; the six open
      ones above need another re-test after the next update
- [x] Release note for the first release, written 14 Nov 2026 in the layout of the UMANG release notes:
      `release-notes/` (Word file and PDF). As finalised by the QE: Namaste Bharat (Web) v1.0.0, platform Production,
      release date 15-11-2026, a beta service, address `https://web.umang.gov.in/web_new/namesteBharat` (a page of the
      UMANG web site; it opens without a login). New Functionality, Implementation Notes and Pending Suggested
      Improvements come from the BRD of 13 Nov 2026 and the About text; Known Issue carries the latency and language
      findings of the 13 Nov run. The QE's list of open defects in the note has 17 bug ids
- [x] Live page tested 29 Nov 2026 (UMANG sign-in > Namaste Bharat, which shows the bot in a frame from
      `/citizenbot/`; headless Playwright MCP). The team's tracker export `website-content-testing/bharatBOT -
      BharatBOT.csv` (since 1 Dec under `2-functional-testing-and-release/`) had 91 rows that day and has 93 since
      3 Dec 2026 (bugs 92-93, improvement requests from the QE, not tested: a button to refresh the response and a
      button to edit the query; their screenshots N92 and N93 are made from the 29 Nov pictures). Bugs 89-91 were added on 29 Nov at the QE's request (other States' pages used
      in State answers, "Answers for national", Life events staying on after "New chat"): the 33 defects that were not closed were re-tested (11 closed, 1 to discuss,
      21 still open) and the product manager's nine points were added as bugs 80-88 (5 reproduced: voice input sends
      by itself after a 1.5 s pause, State "Change" does not update the answer, no feedback or speaker icons on Life
      events, Life events turns are not part of the chat context, abusive messages get three different replies; 2 not
      reproduced: scroll-down button, tour on landing; 2 already fixed). Evidence with captions in
      `website-content-testing/retest-evidence-20261129/` (35 pictures, snipboard links in the sheet). The site was
      redesigned after 14 Nov: one ask page with Life events, voice input, a tour and a single About page
- [ ] Open after the 29 Nov test: (a) the live page sends its questions to `apigw-uat.umangapp.in` and the UMANG side
      panel shows "For Staging Environment!": confirm with the owner whether that is intended; (b) the bot's own
      addresses (`/citizenbot/...`) ask for a user name and password outside UMANG, and `/citizenbot/hi/about` gives
      "Access Denied"; (c) phone checks (bugs 8 and 63) were done at phone width in desktop Chrome, not on a phone
- [x] Ingestion gap check, 3 Dec 2026 (folder `2-functional-testing-and-release/Indexed Websites Analysis/`, outside this
      repository; its `README.txt` maps the folder). The list of ingested sites of 3 Dec (2,281 rows) was compared with the
      central sections of the Government of India web directory (igod.gov.in: 5,032 rows, 4,525 distinct sites). A site
      counts as verified only with three proofs: the directory row, the .IN registry record of its domain (gov.in through
      National Informatics Centre, or a name under nic.in) and a live check. Result in
      `Central-government-websites-not-ingested_2026-12-03.xlsx`: 1,014 directory sites are already in the list (265 of
      them "not yet indexed"); 299 verified sites are recommended for ingestion (75 high, 224 medium priority); 666
      verified sites are not recommended; 532 could not be verified live; 686 are on domains not reserved for government
      and are not counted as verified; 1,328 are individual Kendriya Vidyalaya sites
- [ ] Open after the gap check: (a) the recommendation is the assistant's judgement and waits for the QE and the owner;
      (b) sites of government bodies on other domains (IITs, AIIMS, public sector companies) need a second proof before
      they can be called verified; (c) State and district sites were not covered; (d) sites that refused the automated
      check or came back empty (for example dodmod.gov.in, mohfw-dohfw.gov.in) should be opened by hand
