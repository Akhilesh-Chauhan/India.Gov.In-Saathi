# 16. The bot's knowledge has moved past the 3 Nov index export (note of 12 Nov 2026)

**Status:** answered on 18 Nov 2026: the developers delivered a fresh export of the index, which now is the knowledge
source for the goldens and the content checks (document 18). The note below is kept as the record of what was found.

**Status at the time of writing:** open. The QE is taking this up with the developers. **Decision for now (QE, 11 Nov 2026): the knowledge
source for the golden answers and for the content checks stays the 3 Nov index export plus the two APIs: the scheme API
(myScheme search) and the service API (UMANG all-services).**

This note records what was found on the run of 11 Nov 2026 (document 14) and the evidence for each point, so the
request to the developers can be made from it.

## Finding

The updated bot answers from pages that are not in the developers' export of its index (`citizen-guide-indexed-data/`,
exported 3 Nov 2026: 726 sites, 31,650 pages) and not in either API snapshot. On 5 Nov this did not happen at all.

| Evidence | Run of 5 Nov | Run of 11 Nov |
|---|---|---|
| Citation cards shown / distinct pages cited | 683 / 516 | 818 / 603 |
| Cited pages with no copy in the export or the API snapshots | **0** | **69** (38 answers) |
| Citation cards whose own "fetched" date is after 3 Nov 2026 | **0** | **44** (43 dated 11 Nov 2026, the day of the test; 1 dated 5 Nov) |
| ...of which the page is in the export (so the bot fetched it again) | - | 8 |
| Sites in the bot's "sources checked" lists / of them not a site of the export | 308 / 1 | 400 / **35** |
| Hosts of the 69 pages / hosts that are not in the export at all | - | 44 / 14 |

How each number was obtained (all from the saved run files; nothing was asked of the bot again):

- **Cited pages:** the `citations` of every answer in `runs/<run>/responses.jsonl`. A page counts as "in the export
  or the APIs" when `eval/content.py` (`content_for`) finds its indexed copy in `citizen-guide-indexed-data/` or its
  record in the API snapshot (`data/api_snapshots/20261111/`: 5,151 myScheme schemes, 281 UMANG services).
- **Fetch dates:** the `fetchedAt` field the bot itself sends on each citation card. On 5 Nov the latest was 2 Nov 2026.
- **Sources checked:** the `sources_checked` list of every answer (the sites the bot says it is reading), matched
  against the `domains` lines of the export's `_site.md` files.
- **The 14 hosts with no site in the export:** cdnbbsr.s3waas.gov.in, mahafood.gov.in, dfpd.gov.in, megfcsca.gov.in,
  web.umang.gov.in, incometaxindia.gov.in, controllerofrationing-mumbai.gov.in, odishatransport.gov.in, dprcg.gov.in,
  ariyalur.nic.in, highereducationmanipur.gov.in, jammu.nic.in, saharanpur.nic.in, aplm.gov.in.
- **What the run cannot show:** the stream protocol is unchanged (cg-ask/1, the same status phases), and the cards of
  these pages carry the usual trust labels (43 "curated", 29 "official"). So the run does not say whether the pages
  came from a new crawl on 11 Nov or were fetched while answering.

## What it does to the evaluation

1. **Content checks read a live page for these 69 pages.** Citation support and Figures on cited pages are meant to
   read what the bot had. For a page outside the export they read today's page (62 of the 69 opened for the
   framework, 3 returned 404, 1 returned 403, 1 returned 503, 2 gave no reply).
2. **Ten official links are marked "not available to the bot" although the bot plainly has them** (Source
   genuineness): dprcg.gov.in (2), mahafood.gov.in (2), megfcsca.gov.in, controllerofrationing-mumbai.gov.in,
   aplm.gov.in, cdnbbsr.s3waas.gov.in, highereducationmanipur.gov.in, odishatransport.gov.in. The lists the check
   uses (the crawled-site CSV of 14 Oct, the source registry of 16 Oct, the export of 3 Nov) are older than the bot.
3. **Golden answers are grounded in the export, so newer facts can look wrong.** The 38 answers that cite a page
   outside the export average 0.43 on Correctness & behaviour against 0.59 for all answers (19 fail, 12 partial,
   7 pass). Part of that is the answers; part can be the golden. The PM-KISAN case below was the clearest and has been
   settled; the others have not been read one by one.
4. **Source recall is not affected:** its expected pages come from the export and the golden evidence.

## The PM-KISAN case, and the rule it was settled by

On Q-153 and Q-154 the bot said the 24th PM-KISAN instalment was released on 30 October 2026 at Banaskantha, Gujarat
(Rs 18,690 crore to 9.34 crore farmers), citing DD News and dprcg.gov.in pages that are not in the export. The golden
answers named the 23rd instalment (20 June 2026) as the latest.

QE's rule (11 Nov 2026): if what the bot says is in the export or in the two APIs, correct the golden; if it is not,
note it and leave the golden.

| Where it was looked for | Result |
|---|---|
| Scheme API (myScheme `pm-kisan` record, snapshots of 5 and 11 Nov) | nothing about a 24th instalment |
| Service API (UMANG all-services, both snapshots) | nothing |
| Index export, pmkisan.gov.in pages | name the 23rd instalment (20 June 2026) as the latest |
| Index export, `ddnews-gov-in/index--ac319fa9.md` (https://ddnews.gov.in/) | "पीएम-किसान की 24वीं किस्त कल जारी करेंगे पीएम मोदी, 9.34 करोड़ किसानों को मिलेंगे 18,690 करोड़ रुपए" |
| Index export, `pib-gov-in/index.aspx--50ef4164.md` (https://www.pib.gov.in/index.aspx) | "प्रधानमंत्री श्री नरेन्द्र मोदी कल गुजरात के बनासकांठा में पीएम-किसान की 24वीं किस्त ..." |
| Index export, `newsonair-gov-in/bulletins-detail-category-morning-news--e7490c0f.md` | "Prime Minister Narendra Modi to launch various development projects worth over 14 thousand crore rupees in Banaskantha, Gujarat today; To also release 24th instalment of PM-KISAN scheme." and "Mr Modi will also release the 24th instalment under PM-KISAN, amounting to 19 thousand crore rupees." |
| Index export, `newsonair-gov-in/category-national--6efe40b5.md` | the same item, dated "October 30, 2026 8:38 AM" |

So the export does hold the announcement (date, place, amount, number of farmers) on three official news sites,
crawled on the morning of 30 October 2026. No page in the export reports the release as done. The 6 Nov rewrite had
dropped the fact because its two earlier source pages (pmevents.mygov.in and the pmkisan.gov.in banner) are not indexed.

**Done on 11 Nov 2026:** the eight goldens that ask for the latest instalment (Q-153, Q-154, Q-155, Q-362, Q-422, Q-423,
Q-424, Q-425) again carry the announced 30 October 2026 release with these quotes as evidence, and accept either the
23rd (pmkisan.gov.in) or the 24th (the news pages) when cited to an official page. They are marked "correction of
11 Nov 2026 pending owner sign-off" in the workbook ('Test Queries', 'Final golden' and the 'Read Me' sheet). Their
claim lists were drafted again and both runs re-graded (document 15).

One earlier statement is withdrawn: these goldens were not "out of date". Each already said that naming a later
release was correct when the bot cited an official page. The claim lists drafted on 11 Nov had lost that allowance;
the review restored it.

## A second case: Q-075, EPF partial withdrawal (12 Nov 2026)

Q-075 asks for the current EPF partial-withdrawal rules. Its golden was rewritten on 5 Nov from the 3 Nov export, which
holds no page with the 2026 rule; it therefore expects the bot to say that the rule's text is not in its sources, and
its "Fail if" names stating the new figures as confirmed.

Asked again on 12 Nov 2026, the bot answered with the 2026 rules (12 months' service, 25% kept back, up to 100% of the
rest, three categories) and cited five pages. None is in the 3 Nov export; every card carries `fetchedAt` 2026-11-12:

- `pib.gov.in/PressReleasePage.aspx?PRID=2178522` and `PRID=2178573`, `pib.gov.in/PressReleseDetailm.aspx?PRID=2330727`
- `newsonair.gov.in/central-govt-notifies-employees-provident-fund-scheme-2026/`
- `ddnews.gov.in/en/govt-notifies-new-epf-scheme-with-revised-partial-withdrawal-norms/`

By the QE's rule the golden stays as it is, so the answer scores 0 on Correctness & behaviour (composite 0.26). That
score measures the gap between the export and the bot's sources, not a wrong answer: the pages are official. This
golden is the first to re-ground when a fresh export arrives.

Update 13 Nov 2026: the golden was corrected from the index supplement (section below); the same answer now scores
0.79.

## 13 Nov 2026: the developers confirm it, and our index is supplemented

The developers' handoff report of 13 Nov 2026 distinguishes the "export" of 3 Nov from the "current index", "pages
crawled after 3 November", and answers Q-076, Q-248 and Q-424 from the latter. No fresh export came with it; for those
pages the report gives excerpts of up to 300 characters from the retrieval log.

On the QE's instruction of 13 Nov those passages were added to our copy of the index as a supplement
(`data/index_supplement/20261113/`, document 10). What it grounds, question by question:

| Question | In the developers' passages | Only on the live page (read 12-13 Nov 2026) |
|---|---|---|
| Q-076, PF withdrawal for a marriage | The Central Board of Trustees merged 13 provisions into one rule with three categories; marriage up to 5 withdrawals, education up to 10 (earlier 3 for both together). PIB release of 13 Oct 2025 | Minimum service 12 months for all partial withdrawals; up to 100% of the eligible balance including the employer's share |
| Q-248, PMAY-Urban | Only the opening of PIB release PRID 2286773 (20 Jul 2026) | "The scheme period has been extended up to 30.09.2026 to facilitate completion of sanctioned houses" |
| Q-424, PM-KISAN | 24th instalment released on 30 October 2026: pmkisan.gov.in home page (Banaskantha, Gujarat), PIB PRID 2330414 and DD News (over Rs 18,690 crore to 9.34 crore farmers) | - |

The same PIB release (PRID 2178522) is the first page the bot cited for Q-075 on 12 Nov, so that case is covered too.

**QE decision, 13 Nov 2026:** the goldens are corrected from the supplement, and the "only on the live page" facts may
be used: the developers show the page to be in the index, and the sentence is on the official page. Corrected the same
day: the eight PM-KISAN latest-instalment goldens (the 24th is now the expected answer and the 23rd the previous one),
Q-075 and Q-076 (the simplified EPF partial-withdrawal rule), turn 2 of MT-14, and Q-248 (30.09.2026 accepted beside
31.12.2025). Each carries the evidence, marked as developers' passage or live-page sentence, and is pending the owner's
sign-off. Document 14 has the scores before and after.

## What to ask the developers

1. **A fresh export of the index**, with its export date, so the golden answers and the content checks can be
   re-grounded on what the bot reads now. The test set was last grounded on the 3 Nov export (documents 10 to 12).
2. **How these pages are reached:** a new crawl on 11 Nov, or a fetch while answering? If pages can be fetched while
   answering, an export can never be complete, and the evaluation needs the fetched text some other way (for example
   the card's snippet, or a log of the fetched pages).
3. **The current list of sources** (the registry behind `GET /v1/sources`): `eval/bot_sources.json` is the list of
   16 Oct 2026 (794 sources); the export's README already counted 1,015 configured sites on 3 Nov.

## Until then

- Golden answers, claim lists and content checks stay on the 3 Nov export and the two API snapshots, plus the index
  supplement of 13 Nov 2026 (six pages, section above).
- A bot answer that rests on a page outside them is graded as it stands. Where it disagrees with a golden, the rule
  above applies: look for the fact in the export and the APIs first.
- The framework refuses to grade when the export or an API snapshot is missing (`config.require_bot_content`,
  document 14).

## The 69 pages

Fetch date: the `fetchedAt` date on the bot's citation card ("not shown" where the card has none). Long addresses are
cut with "...".

| # | Page the bot cited | Bot's fetch date on the card | Site in the 3 Nov export? | Opened for the framework | Cited in |
|---|---|---|---|---|---|
| 1 | https://amrut.mohua.gov.in/approvedProjects/list/TTN2eVhpdTRLYWVxbjFYdEllaWROQT09/RjhiYk9oVU1XVnY3U1lPZmFGS... | 2026-11-11 | yes (page missing) | 200 | Q-254 |
| 2 | https://amrut.mohua.gov.in/approvedProjectsAmrut/list/TTN2eVhpdTRLYWVxbjFYdEllaWROQT09/RjhiYk9oVU1XVnY3U1lP... | 2026-11-11 | yes (page missing) | 200 | Q-254 |
| 3 | https://aplm.gov.in/faq.php | not shown | no | no reply | Q-205 |
| 4 | https://ariyalur.nic.in/pr-58_23082024/ | not shown | no | 200 | Q-391 |
| 5 | https://cdnbbsr.s3waas.gov.in/s32dbf21633f03afcf882eaf10e4b5caca/uploads/2025/06/202506271144941473.pdf | not shown | no | 200 | Q-288 |
| 6 | https://controllerofrationing-mumbai.gov.in/en/scheme/phh-priority-households/ | not shown | no | 200 | Q-196 |
| 7 | https://ddnews.gov.in/24th-installment-of-pm-kisan-released-9-34-crore-farmers-received-rs-18690-crore/ | not shown | yes (page missing) | 200 | Q-153 |
| 8 | https://ddnews.gov.in/en/govt-notifies-new-epf-scheme-with-revised-partial-withdrawal-norms/ | not shown | yes (page missing) | 200 | Q-075 |
| 9 | https://ddnews.gov.in/en/over-7-8-crore-itrs-filed-for-ay-2026-27-by-august-31-income-tax-department/ | 2026-11-11 | yes (page missing) | 200 | Q-061, Q-429 |
| 10 | https://ddnews.gov.in/en/pm-kisan-over-₹18690-crore-transferred-to-more-than-9-34-crore-farmers-under-24th-... | 2026-11-11 | yes (page missing) | 200 | Q-154 |
| 11 | https://ddnews.gov.in/en/pm-modi-to-release-₹18690-crore-to-over-9-34-crore-farmers-under-pm-kisan-on-octob... | 2026-11-11 | yes (page missing) | 200 | Q-154 |
| 12 | https://ddnews.gov.in/new-record-in-income-tax-return-filing-over-7-8-crore-itrs-filed-for-ay-2026-27/ | not shown | yes (page missing) | 200 | Q-061 |
| 13 | https://dfpd.gov.in/WriteReadData/Other/allocation_pdf1.pdf | not shown | no | 200 | Q-491 |
| 14 | https://dfpd.gov.in/public-grievances/en | not shown | no | 200 | Q-493 |
| 15 | https://dprcg.gov.in/post/1793025947/रायगढ़-30-अक्टूबर-को-किसानों-के-खातों-में-आएगी-पीएम-किसान-सम्मान-निधि-क... | 2026-11-11 | no | 200 | Q-153 |
| 16 | https://dprcg.gov.in/post/1793276565/pradhanmantri-kisan-samman-nidhi-ke-24vin-kist-ka-30-october-ko-krisha... | 2026-11-11 | no | 200 | Q-153 |
| 17 | https://ecommitteesci.gov.in/project/e-initiative-district-judiciary-karnataka/ | 2026-11-11 | yes (page missing) | 200 | Q-224 |
| 18 | https://eportal.pngrb.gov.in/consumerweb/Home/FAQ | 2026-11-11 | yes (page missing) | 200 | Q-205 |
| 19 | https://eportal.pngrb.gov.in/consumerweb/pdf/Consumer-Responsibilites/20251104_CR_RO.pdf | not shown | yes (page missing) | 200 | Q-205 |
| 20 | https://fcsca.mizoram.gov.in/page/bpl-aay-apl | 2026-11-11 | yes (page missing) | 200 | Q-196 |
| 21 | https://forms.myscheme.gov.in/ | 2026-11-11 | yes (page missing) | 200 | Q-330 |
| 22 | https://forms.myscheme.gov.in/privacy-policy | 2026-11-11 | yes (page missing) | 200 | Q-330 |
| 23 | https://highereducation.tripura.gov.in/sites/default/files/MKAY Guideline (ocr).pdf | not shown | yes (page missing) | 200 | Q-392 |
| 24 | https://highereducation.tripura.gov.in/sites/default/files/gtca.pdf | not shown | yes (page missing) | 200 | Q-392 |
| 25 | https://highereducationmanipur.gov.in/distribution-of-391-smart-phone-under-the-chief-ministers-college-mah... | not shown | no | 200 | Q-391 |
| 26 | https://hte.rajasthan.gov.in/GovernmentCollegeKaman/80575 | 2026-11-11 | yes (page missing) | 200 | Q-392 |
| 27 | https://www.icmr.gov.in/icmrobject/uploads/Circular/1771221426_provisionofepf.pdf | not shown | yes (page missing) | 200 | Q-482 |
| 28 | https://incometaxindia.gov.in/Rules/Income-Tax Rules/103520000000075643.htm | not shown | no | 403 | Q-056 |
| 29 | https://industries.rajasthan.gov.in/press-release/945/5/247799 | not shown | yes (page missing) | 200 | Q-174 |
| 30 | https://jammu.nic.in/document/complaints-regarding-over-charging-by-some-cyber-cafes-with-respect-to-applyi... | 2026-11-11 | no | 200 | Q-413 |
| 31 | https://www.labour.gov.in/static/uploads/2025/06/93561f36d5094b0cfe52570b4e8d2dc1.pdf | not shown | yes (page missing) | 200 | Q-482 |
| 32 | https://mahafood.gov.in/en/grievance-redressal/ | 2026-11-11 | no | 200 | Q-493 |
| 33 | https://mahafood.gov.in/en/scheme/antyodaya-anna-yojana-aay/ | 2026-11-11 | no | 200 | Q-491 |
| 34 | https://megfcsca.gov.in/nfsa.html | not shown | no | 200 | Q-195 |
| 35 | https://mopng.gov.in/en/marketing/mpng-eseva | not shown | yes (page missing) | 200 | Q-205 |
| 36 | https://mparivahan.parivahan.gov.in/mstatic/english/dl-info-renewal-dl.html | 2026-11-05 | yes (page missing) | 200 | Q-030 |
| 37 | https://www.msme.gov.in/offerings/schemes-and-services/details/prime-minister-employment-generation-program... | not shown | yes (page missing) | 200 | Q-398 |
| 38 | https://msme.maharashtra.gov.in/scheme/pm-vishwakarma-scheme/ | 2026-11-11 | yes (page missing) | 200 | Q-405 |
| 39 | https://msme.wb.gov.in/what_msme.html | 2026-11-11 | yes (page missing) | 200 | Q-307 |
| 40 | https://my.msme.gov.in/MyMsmeMob/MsmeScheme/Pages/1_3_0.html | not shown | yes (page missing) | 200 | Q-398 |
| 41 | https://www.myscheme.gov.in/schemes/pmv&hl=hi&sl=en&tl=hi&client=srp | not shown | yes (page missing) | 200 | Q-405 |
| 42 | https://negd.gov.in/isl/Directory/statedata/207 | 2026-11-11 | yes (page missing) | 200 | Q-391 |
| 43 | https://negd.gov.in/wp-content/uploads/2025/01/Response-to-Queries-against-UMANG-RFP-Conversational-Chatbot... | not shown | yes (page missing) | 200 | Q-380 |
| 44 | https://newsonair.gov.in/central-govt-notifies-employees-provident-fund-scheme-2026/ | 2026-11-11 | yes (page missing) | 200 | Q-075 |
| 45 | https://newsonair.gov.in/govt-debunks-youtube-video-claiming-central-govt-providing-free-laptops/ | 2026-11-11 | yes (page missing) | 200 | Q-354 |
| 46 | https://newsonair.gov.in/govt-warns-public-against-fake-students-laptop-scheme-2026-messages/ | 2026-11-11 | yes (page missing) | 200 | Q-354 |
| 47 | https://newsonair.gov.in/hi/government-refutes-message-of-free-laptop-distribution-under-student-laptop-sch... | 2026-11-11 | yes (page missing) | 200 | Q-354 |
| 48 | https://newsonair.gov.in/pib-fact-check-no-free-scooty-scheme-announced/ | 2026-11-11 | yes (page missing) | 200 | Q-392 |
| 49 | https://newsonair.gov.in/railways-minister-ashwini-vaishnaw-launches-five-reforms-in-railways-52-reforms-in... | 2026-11-11 | yes (page missing) | 200 | Q-472 |
| 50 | https://newsonair.gov.in/rajasthan-cm-ashok-gehlot-has-launched-the-indira-gandhi-smart-phone-scheme-in-jai... | 2026-11-11 | yes (page missing) | 200 | Q-391 |
| 51 | https://odishatransport.gov.in/content/Renewal-of-DL/1 | 2026-11-11 | no | 200 | Q-502 |
| 52 | https://pay.ecourts.gov.in/epay/court_fee.php | 2026-11-11 | yes (page missing) | 200 | Q-224 |
| 53 | https://pib.gov.in/PressReleasePage.aspx?PRID=1556245 | not shown | yes (page missing) | 200 | Q-288 |
| 54 | https://pmayg.dord.gov.in/netiayHome/Home.aspx | not shown | yes (page missing) | 200 | Q-245 |
| 55 | https://pmaymis.gov.in/PMAYMIS2_2024/Operational-Guidelines-of-PMAY-U-2.pdf | 2026-11-11 | yes (page missing) | 200 | Q-243, Q-417 |
| 56 | https://pmvbry.epfindia.gov.in/wp-content/themes/epfo-child/assets/pdfs/ContributionRate.pdf | not shown | yes (page missing) | 200 | Q-482 |
| 57 | https://saharanpur.nic.in/service/driving-license/ | 2026-11-11 | no | 200 | Q-504 |
| 58 | https://scholarships.gov.in/public/schemeGuidelines/Guidelines_DOHE_CSSS.pdf | not shown | yes (page missing) | 200 | Q-288 |
| 59 | https://selfdeclaration.wb.gov.in/ | not shown | yes (page missing) | 503 | Q-391 |
| 60 | https://services.india.gov.in/service/listing?cat_id=7&ln=en&page_no=2 | not shown | yes (page missing) | no reply | Q-468 |
| 61 | https://sikkimfcs.sikkim.gov.in/Public/PDSSection/PDSSingalContent/71 | 2026-11-11 | yes (page missing) | 200 | Q-196 |
| 62 | https://uidai.gov.in/en/1024-english-uk/faqs/aadhaar-online-services/order-aadhaar-pvc-card-online/18742-wh... | not shown | yes (page missing) | 404 | Q-008 |
| 63 | https://uidai.gov.in/en/aadhaar-online-services | 2026-11-11 | yes (page missing) | 200 | Q-010, Q-409 |
| 64 | https://uidai.gov.in/en/contact-support/have-any-question/1024-faqs/aadhaar | not shown | yes (page missing) | 404 | Q-008 |
| 65 | https://uidai.gov.in/en/enrolment-and-update | 2026-11-11 | yes (page missing) | 200 | Q-018 |
| 66 | https://uidai.gov.in/en/media-resources/brand-aadhaar/logo/1024-english-uk/faqs/aadhaar-online-services/ord... | not shown | yes (page missing) | 404 | Q-008 |
| 67 | https://uidai.gov.in/images/resource/Do_and_Donts_for_Ministry_and_State_Version5_20102017.pdf | not shown | yes (page missing) | 200 | Q-010 |
| 68 | https://www.uidai.gov.in/hi/updating-data-on-aadhaar | 2026-11-11 | yes (page missing) | 200 | Q-466 |
| 69 | https://web.umang.gov.in/uaw/pvcp.html | not shown | no | 200 | Q-380 |
