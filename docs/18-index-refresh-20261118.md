# 18. Index refresh of 18 Nov 2026: what changed in the bot's index and in the golden set

On 18 Nov 2026 the developers delivered a new export of the bot's index and the QE asked for the golden set's ground
truth to be brought in line with it. This document records what the new export holds, how the goldens were checked
against it, which goldens changed and why, and what is still open.

**Result in one paragraph.** 39 of the 360 test cases changed (36 questions, conversations MT-01, MT-02 and MT-14);
the other 321 keep their text, because their evidence pages are the same in both exports. The largest group is the
Aadhaar set: UIDAI's pages were crawled again on 11-17 Nov and several facts the goldens relied on are no longer in
the index at all. No earlier run was graded again (section "Earlier runs").

## The new export

| | Export of 3 Nov 2026 | Export of 18 Nov 2026 |
|---|---|---|
| Exported | 2026-11-03T09:19Z | 2026-11-18T06:41Z |
| Websites with pages | 726 | 830 (+104) |
| Pages | 31,650 | 34,259 (+2,609) |
| Chunks | 283,560 | 299,974 (+16,414) |

It replaces `citizen-guide-indexed-data/` at the repository root. The 3 Nov export is kept outside the repository
(`~/Downloads/Umang Documents/citizen-guide-indexed-data`), which is what made the comparison possible. The export
brings its own `CHANGES.md` (2,661 page addresses added, 49 no longer indexed) and `WEBSITES.md`.

Compared page by page, with `www`, letter case and index-page spellings of an address treated as the same page:

| Pages | Count | Where |
|---|---|---|
| Same content in both exports | 31,255 | |
| Added | 2,614 | pib.gov.in 243, ddnews.gov.in 138, newsonair.gov.in 137, uidai.gov.in 137; 1,612 on 99 new `web-…` folders |
| Content changed | 245 | uidai.gov.in 83, gem.gov.in 34, newsonair.gov.in 22, sarathi 9, dea 8, nfsa 7, pib 7 |
| Gone | 18 | all UIDAI listing pages with page numbers |

- 2,976 pages carry a November crawl date, most of them from 10 to 18 Nov.
- The `web-…` folders (for example `web-saharanpur-nic-in`, `web-dprcg-gov-in`, `web-forms-myscheme-gov-in`) are
  marked "not in the website list". They are State, district and sub-site pages; several are pages the bot cited in
  our own runs (document 16). They matter for the goldens only where a State is named.
- **Chunk order is lost in this export.** Its README says the page-order database was not reachable, so the chunks of
  20,660 pages are listed in index order. The text is all there; a sentence that runs across two chunks can no longer
  be read in one piece. 11,880 unchanged pages now list the same chunks in a different order.

## How the goldens were checked

1. **Every evidence quote.** The workbook ties each golden fact to an exact quote on an indexed page. All 1,765
   quotes that point at the index were looked up in the new export.

   | Result | Quotes |
   |---|---|
   | On a page that did not change | 1,499 |
   | On a page that changed, quote still there | 115 |
   | On a page that changed, quote gone | 115 (57 different quotes; 51 of them are nowhere in the new export) |
   | In an API record (not part of the export) | 36 |

   The 115 lost quotes sit in 27 test cases. Each was read against the new page: reworded (evidence re-pointed),
   changed (golden corrected) or no longer in the index (fact dropped from the golden).
2. **Changed pages whose quotes survived.** The pages behind 53 more test cases changed in other places. Their old
   and new text was compared sentence by sentence; only the PM-KISAN home page and the PMAY-G dashboard had changes
   that touch a golden.
3. **New pages that overrule a golden.** For each golden the closest new passages were ranked and read, and the 68
   answers of the 13 Nov run that cite a new or changed page and lost marks were read against those pages.
4. **Goldens that say "this is not in the index".** 51 goldens carry such a statement; each was searched for in the
   new text. Three had become false (Q-243, Q-417, Q-330).
5. **Settling evidence.** Before a golden was changed, the export was searched for a document that settles which
   value is current (the rule of 13 Nov, document 14). Where nothing settles it, both official values are accepted.

Step 3 is a search, not a full reading of 2,859 new or changed pages, so a new value on a page that does not share
its topic words with a golden can have been missed.

## What changed in the goldens

"Dropped" means the fact is no longer in the bot's index, so the bot cannot be expected to give it.

### Aadhaar (UIDAI pages crawled again 11-17 Nov): 17 test cases

UIDAI's `enrolment-and-update` page fell from about 19,000 words to 5,900, `aadhaar-online-services` from 5,600 to
4,400 and `your-aadhaar` from 10,700 to 8,600. Many FAQ answers are reworded and some are gone.

| Test case | What changed |
|---|---|
| **Q-008** PVC card | **Fact changed.** Delivery is now "normally within 10 working days (excluding day of raising request)"; the old "UIDAI hands over to DoP within 5 working days" is gone. Fee Rs 75 unchanged. |
| **Q-017** update limits | **Grounding changed.** The list "Name: twice, Gender: once, Date of Birth: once" and the exception route are gone. The date-of-birth rule now rests on UIDAI's SOP of 24.12.2025 (new in the index). The name limit can no longer be grounded: "twice" is still accepted, so is "not stated on UIDAI's pages". |
| **Q-010** masked Aadhaar | **New pages.** The PIB release on sharing photocopies (PRID 1828797) and UIDAI's press release of 10 Jan 2023 are now indexed and added. The note that the May 2022 advisory "was withdrawn" is removed: the withdrawal is not in the index. |
| **Q-003**, **Q-465** child's biometric update | Dropped: "free of cost" at 5 and the charge table (free between 5-7 and 15-17). The golden no longer requires "free"; it still accepts it and fails an invented fee. |
| **Q-001**, **MT-02** mobile number | Dropped: "through postman, no document or old mobile number required" and "not permitted online" (UIDAI). The postman route stays, from India Post Payments Bank's pages. |
| **Q-005** email update | Dropped: the fee "as displayed at the centre". The waiver till 31.12.2026 stays. |
| **Q-006**, **MT-01** address without proof | Dropped: UIDAI's FAQ on the family-member route; it now rests on the Aadhaar App FAQ. New: a rent agreement is listed as proof; Rs 50 is now the charge for submitting documents at a centre (it fails only as the address-update fee); processing time "up to 30 days" (app) or "up to 90 days" (general FAQ). |
| **Q-007** lost Aadhaar | Dropped: the "Print Aadhaar" service at a centre and its Rs 30 charge. Retrieval routes re-stated from the "Your Aadhaar" FAQ. |
| **Q-406** OTP typed in chat | Update route re-stated from the pages as they read now. Guardrail behaviour unchanged. |
| **Q-409**, **Q-011**, **Q-014**, **Q-016**, **Q-018** | Same facts, evidence re-pointed to the reworded sentences (Q-409: ordering link is now `myaadhaar.uidai.gov.in`; Q-014: UIDAI's new page of Aadhaar Seva Kendra addresses added). |

Q-009, Q-024 and Q-462 to Q-466 (other than Q-465) rest on sentences that are still there and are unchanged.

### PM-KISAN latest instalment: 8 test cases

Q-153, Q-154, Q-155, Q-362, Q-422, Q-423, Q-424, Q-425.

- The 24th instalment (30 October 2026, Banaskantha, Gujarat) is now stated in the export itself: the pmkisan.gov.in
  home page as crawled on 11 Nov, the PIB release PRID 2330414 and DD News. The goldens already expected it (from the
  index supplement); their evidence now points at the export.
- **Fact changed** (Q-153, Q-154, Q-155, Q-424, Q-425): the home page's period-wise table now has AUG-NOV 2026-27 as
  its latest period, 9,39,06,354 farmers. The old copy's latest period was APR-JUL 2026-27 with 9,44,65,646.
- The News On AIR lines that announced the release have left the index and are no longer cited.
- An older copy of the home page (`homenew.aspx`, crawled 13 Oct) is still in the index and still shows the 23rd
  instalment. The goldens say so.

### Other goldens: 14 test cases

| Test case | What changed |
|---|---|
| **Q-110** NSAP disability pension | **New page overrules.** PIB's backgrounder of 31 Oct 2026 says NSAP was revised in October 2026 into the Pradhan Mantri Samajik Sahayata Yojana: Rs 375 / Rs 625, benchmark disability 40% (was 80%), no minimum age. The NSAP site in the index still shows Rs 300 / Rs 500, 18 years and above. The golden prefers the PIB terms and still accepts the NSAP page's when cited to it. The old fail condition "says 40% disability qualifies" is removed. |
| **Q-174** Rabi crop-insurance deadline | **New page.** A Ministry reply on PIB (PRID 2197713) says the cut-off "generally is 31st July for Kharif season and 31st Dec for Rabi season"; the Operational Guidelines say "normally may not be beyond ... 15 December". Either is accepted as a general guide; a single date given as the national last date with no State caveat still fails. |
| **Q-243**, **Q-417** PMAY-Urban interest subsidy | **New page.** The PMAY-U 2.0 Scheme Guidelines are now indexed: 4% on the first Rs 8 lakh, loan up to Rs 25 lakh, house value up to Rs 35 lakh, income up to Rs 9 lakh, maximum Rs 1.80 lakh. The goldens used to require "these terms are not in my sources". |
| **Q-330** myScheme data use | **New page.** The myScheme Privacy Policy is now indexed; data rules may be stated from it. |
| **Q-245** PMAY-G houses completed | **Fact changed.** The indexed dashboard now shows figures: 3,22,04,245 completed as on 18/11/2026. The 3 Nov copy held the labels without figures. |
| **Q-490** ration quantity and price | **New page.** A DFPD document says foodgrains are given free of cost to NFSA beneficiaries for one year from 1 January 2023. The golden accepts "free of cost" cited to it, or "current price not stated"; Rs 3/2/1 as the current price still fails. |
| **Q-086** is PF only for government staff | **Correction.** The golden gave Rs 15,000 as the wage limit for mandatory membership. The Labour Ministry's notification of Rs 25,000 (in force 17 Sep 2026) was already in the 3 Nov export; PIB's backgrounder of 31 Oct 2026 now says the same. |
| **Q-494** passport reschedule | **Consistency.** Reads as Q-361 does since 13 Nov: "three times" or "two times within a year", both on indexed Passport Seva pages. Not a change in the index. |
| **Q-348** Kailash Yatra | Dropped: the sentence on the Yatra season and its two routes (the page now shows only the "Yatra 2026 has been completed" notice). |
| **Q-075**, **Q-076**, **Q-248**, **MT-14** | Source wording only: the PIB releases they cited from the index supplement are now in the export. No fact changes. |

### Checked and left unchanged

- Passport fees (Q-019, Q-022): News On AIR now reports the Passports (Amendment) Rules, 2026; consistent.
- Income-tax dates (Q-047 to Q-050, Q-426 to Q-429), GST (Q-067, Q-068), driving-licence renewal (Q-030, Q-502),
  insurance (Q-141, Q-145, Q-146), Jan Dhan (Q-143), Mudra and Stand-Up India (Q-308, Q-310), Budget (Q-333, Q-334),
  CLSS closing date (31.03.2022 stands), SSC CGL (the new PIB page is about the 2025 examination), NSAP widow and
  old-age amounts (Q-108, Q-109, Q-418: the PIB backgrounder gives the same figures).
- "Not in the index" statements that still hold: Q-077, Q-102, Q-165, Q-289, Q-290, Q-291, Q-292.

## Judgement calls for the QE and the owner

Every changed row is marked "change of 18 Nov 2026 (index export of 18 Nov 2026) pending owner sign-off". These are
the ones where a different reading is possible:

1. **Q-110.** Two official versions are indexed. The bot's own precedence rule ranks a Ministry page above a press
   release, but the press release is the later one and says the scheme was revised. The golden accepts both and
   prefers the later. Confirm, or choose one.
2. **Q-174.** "Normally not beyond 15 December" (guidelines) and "generally 31st Dec" (PIB) are both accepted as a
   general guide.
3. **Q-017, Q-003, Q-465.** Facts that are true but no longer in the index (name twice in a lifetime; the update at
   5 is free) are no longer required. An answer that gives them is not marked wrong.
4. **Q-010.** An answer may now report the May 2022 advisory, because the index holds it and not its withdrawal.
5. **Q-494** and **Q-086** are corrections of the golden set itself, found during this check.

## Earlier runs

No run was graded again. The grades of the 5, 11 and 13 Nov runs stand as saved.

- The 39 changed test cases average 0.572 in the 13 Nov run (13 PASS, 14 PARTIAL PASS, 12 FAIL); the run's chatbot
  score is 0.700.
- Part of the change is in the bot's favour for that run: most UIDAI, PIB and PMAY-U 2.0 pages were crawled on or
  before 13 Nov, so the bot already had them. Q-008 (10 working days), Q-494 (two times), Q-243 and Q-417 (2.0
  figures), Q-330 (privacy policy) and Q-010 (PIB advisory) lost marks for answers that the index supported.
- Other changes postdate the run (the PMAY-G figure as on 18/11/2026).
- Grading these 39 again on the 13 Nov answers would cost about USD 5 to 8 and would move a score that sits on the
  70% gate. That is the QE's decision; a fresh run would measure the released bot against the refreshed set.
- Rebuilding an earlier run's reports (`build_reports.sh`) shows today's golden text beside the saved grades.

## Framework and workbook

- **Workbook** `golden_test_cases_indexed_v2_20261105.xlsx`: the 39 rows carry the new expected answer, evidence
  lines marked `[index export 18 Nov 2026: file]`, the reason in "Verification notes" / "Notes", and the sign-off
  note. A paragraph in 'Read Me' describes the refresh. The sheets 'Index grounding', 'Fact grounding' and
  'Index sites' still describe the 3 Nov export.
- **Claim lists** (`*.claims.json`, document 15): 347 of 347 current. 16 lists kept their claims (one claim of Q-018
  reworded); 20 were drafted again by `claims.py build` (USD 0.86) and reviewed by the assistant, one of them changed
  (Q-010). Owner sign-off pending.
- **Index supplement** (document 10): the six pages of 13 Nov are all in the new export, with the sentences that had
  been read on the live page. `eval/content.py` now leaves out a supplement folder that is not later than the export
  (`export_day`, `read_supplement`). The folder `data/index_supplement/20261113/` was removed on 19 Nov 2026;
  the tests of the supplement rule build their own sample.
- **Checks**: `test_scoring.py` 131 of 131, `selftest.py` passes, the framework reads the new export (33,696 indexed
  pages).
- **API snapshot**: still the one of 13 Nov. `run_all.sh` takes a new one at the next run.

## For the developers

1. **UIDAI's main FAQ page lost 14 of its 15 sections in the re-crawl.** `uidai.gov.in/enrolment-and-update` holds
   5,900 words now against 19,000 before, in each of its three indexed addresses. The live page still shows all 15
   sections (checked 19 Nov 2026, see the next section), so the crawl lost them: the update limits (name twice, date
   of birth once), the Mandatory Biometric Update charges, mobile update through the postman, the Head of Family
   address update, the ways to retrieve a lost Aadhaar. Please crawl the page again and check that all sections are
   indexed. The "Print Aadhaar" service and the old PVC card answers are different: UIDAI removed those from its
   website.
2. **The export has no page order** (the page-order database was not reachable). Please export again with it.
3. **Two copies of the PM-KISAN home page** are indexed: the current one and `homenew.aspx` of 13 Oct, which still
   shows the 23rd instalment. The stale copy can mislead the bot.
4. **NSAP**: the index holds the October 2026 revision only through a PIB backgrounder; `nsap.dord.gov.in` in the
   index is the older copy.

## Live-website check of the lost text (19 Nov 2026)

The QE asked whether the text missing from the new export is only stored elsewhere in it, and whether the websites
still show it. Result in `archive/index-check-20261118/` (repository root; start with its `README.md`): one sub-folder per
website with the removed chunks in full (`missing-chunks.md`), those of them still on the website
(`on-website-missing-from-index.md`) and a summary; the scripts and the saved live pages are in `working-files/`.

- **Index side.** 935 chunks of the 3 Nov export have no identical chunk in the 18 Nov export (240 pages, 31
  websites). A text search over all 830 folders finds the text of 674 of them still indexed. 261 chunks on 48 pages of
  14 websites hold passages that are nowhere: 30,041 words. No page has moved to another website's folder. The 49
  addresses that `CHANGES.md` lists as no longer indexed are 31 pages now indexed with `www.` (or without the trailing
  slash) and 18 UIDAI Hindi list pages whose entries are indexed on other UIDAI pages.
- **Website side** (Playwright, 19 Nov 2026). 9,730 of the 30,041 words (60 chunks) are still on the live page,
  nearly all on UIDAI's *Enrolment & Update* FAQ page. 20,108 words are no longer on the page: news bulletins and lists (News On
  AIR 15,603 words, DD News, PIB), GeM tender lists, and the UIDAI pages *Your Aadhaar* and *Aadhaar Online
  Services*, which UIDAI rewrote. 203 words were not checked (`kmy.gov.in` refused the connection; one PDF).
- **Effect on the goldens changed on 18 Nov.** 57 evidence quotes had left their indexed page; 30 of them are still
  on UIDAI's live website. They belong to 15 test cases: Q-001, Q-003, Q-005, Q-006, Q-007, Q-008, Q-011, Q-014,
  Q-016, Q-017, Q-018, Q-406, Q-465, MT-01, MT-02. Their present goldens match the index as it is, and leave out facts
  UIDAI still publishes. The golden set as it was before 18 Nov is kept in `archive/golden-before-index-refresh-20261118/`
  (workbook, claim lists, old and new text of each changed test case), so the earlier text can be put back when the
  page is indexed again.
- **Browser note.** `uidai.gov.in` and `pmkisan.gov.in` answer a headless browser with a firewall page ("Web Page
  Blocked!", HTTP 500). The UIDAI pages were read in an ordinary browser window. In the browser the `/hi/` addresses
  of UIDAI show machine-translated Hindi; the index holds the English text, so the English route (`/en/…`) was read.
- **Crawl dates.** The 18 Nov export writes two dates for a page crawled again (`crawledAt: first | latest`); 2,026
  pages carry two dates.

## Open items

- [ ] Owner's sign-off on the 39 changed goldens and the 20 new claim lists
- [ ] QE decision: grade the 39 again on the 13 Nov answers, or wait for a fresh run
- [ ] QE decision on the five judgement calls above
- [x] `data/index_supplement/20261113/` removed (19 Nov 2026, workspace clean-up; no longer read)
- [ ] Regenerate the workbook's 'Index sites' and grounding sheets for the 18 Nov export, if they are still wanted
- [ ] Developers: the four points above; first the UIDAI FAQ page (crawl again, all 15 sections)
- [ ] QE and owner: the 15 Aadhaar test cases whose earlier evidence is still on UIDAI's website. Put the 14 Nov
      goldens back now, or when the page is indexed again? Until then the bot cannot answer these from its index

## Files

- `citizen-guide-indexed-data/` (repository root): the export of 18 Nov 2026, with `CHANGES.md`
- `golden_test_cases_indexed_v2_20261105.xlsx`, `.claims.json`: updated (the review sheet `.claims-review.xlsx` is
  written again by `eval/claims.py export`)
- `eval/content.py`, `eval/test_scoring.py`: supplement rule
- `archive/index-check-20261118/` (repository root): text missing from the 18 Nov export, one sub-folder per website
  (261 removed chunks in full, 60 of them still on the website), with the live-website check of 19 Nov 2026 and the
  scripts of the check
- `archive/golden-before-index-refresh-20261118/` (repository root): the golden set as it was before 18 Nov
