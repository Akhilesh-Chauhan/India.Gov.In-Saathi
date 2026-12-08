# 22. Index refresh of 4 Dec 2026: what changed in the bot's index and in the golden set

On 4 Dec 2026 the developers delivered a new export of the bot's index, twice the size of the one of 18 Nov. On 5 Dec
the QE asked for the ground truth of every test case, in both test sets, to be brought in line with it and with fresh
snapshots of the two APIs. This document records what the new export holds, how the goldens were checked, which
goldens changed and why, how sources that disagreed were settled, and what the developers should know.

**Result in one paragraph.** All 498 questions and 25 conversations were re-checked. The expected answer changed in 102
test cases (96 questions, 6 conversations); in 45 more only the evidence was re-pointed; 376 were left as they are,
each with a note of the re-check. In 31 of the 102, official sources in the index disagreed and nothing in the index
settled which is current; on the QE's instruction the official websites were checked on 5 Dec 2026 and the golden now
states the value they show as current (section "Sources that disagreed"). No query was changed. The answers and
passages of the run of 4 Dec (`bot_response`, `retrieve_context`) were not touched, and no run was graded again. The
claim lists of the 96 changed questions were drafted again on 6 Dec 2026, after the QE renewed the AWS session, and
reviewed the same day: 88 stand as drafted and 8 were changed (section "Framework, claim lists and workbook"). On
6 Dec 2026 the QE signed off the 102 changed goldens, the 116 claim lists of the live set that were still pending
were reviewed as well, and the framework was prepared for a run on this export (section "After the refresh").

## The new export

| | Export of 18 Nov 2026 | Export of 4 Dec 2026 |
|---|---|---|
| Exported | 2026-11-18T06:41Z | 2026-12-04T11:49Z |
| Websites with pages | 830 | 2,191 (+1,361) |
| Pages | 34,259 | 68,805 (+34,546) |
| Chunks | 299,974 | 542,648 (+242,674) |

Each export now has its own folder: `data/citizen-guide-indexed-data_04122026/` (read by the framework) and
`data/citizen-guide-indexed-data_18112026/` (kept to compare). Both are git-ignored.

Compared page by page, by page address (`eval/content.py`, `url_key`):

| Pages | Count | Where |
|---|---|---|
| Same content in both exports | 32,638 | |
| Added | 34,268 | 28,439 on 1,361 website folders that are new (State, district and department sites); of the rest pib.gov.in 1,484, ddnews.gov.in 469, cag.gov.in 394, newsonair.gov.in 333 |
| Content changed | 1,454 | newsonair.gov.in 60, pib.gov.in 48, ddnews.gov.in 44, uidai.gov.in 39, gem.gov.in 26, incometax.gov.in 24, epfo.gov.in 19, eshram.gov.in 19 |
| Gone | 22 | swayam.gov.in 8, the rest single pages; no website was lost |

- Pages are compared by the set of their chunks' `contentHash`, not by text order: the export of 18 Nov had lost the
  reading order, and this one has it again.
- 52 changed pages lost more than 300 words. Two of them are quoted by goldens: the India Post home page and the
  e-Shram FAQ.
- UIDAI's main *Enrolment & Update* FAQ page is still the short copy of 18 Nov (5,914 words) at all four of its indexed
  addresses. 62 UIDAI pages were added, among them four new sub-site folders (`web-backend-uidai-gov-in` and others).
- **API snapshots** were taken again on 5 Dec 2026 (`data/api_snapshots/20261205/`): 5,144 myScheme schemes (99 added,
  59 removed, about 9 with a changed text field) and 284 UMANG services (3 added, 1 removed, 16 changed).

## How the goldens were checked

The work followed the brief in `archive/index-refresh-20261204/PROMPT.md` (QE's machine). Its working files, scripts
and reports are in that folder; nothing of it is in `docs/`.

1. **Restore point.** The dataset as it was is in `archive/golden-before-index-refresh-20261204/`.
2. **Every evidence quote.** All 2,714 evidence quotes of 480 test cases were looked up in the new export and the new
   API snapshot (43 test cases have no evidence: they test behaviour only).

   | Result | Quotes |
   |---|---|
   | On its page, or in its API record | 2,576 |
   | Not on its page on 18 Nov either (a copy of a live page of 28 Oct, or text that stands elsewhere in the index) | 98 |
   | Moved to another page of the same website since 18 Nov | 25 |
   | Lost since 18 Nov | 15, in six test cases |

3. **Changed pages.** 62 changed pages are quoted by 130 test cases. Each was compared sentence by sentence with its
   earlier copy.
4. **The bot's answers of 4 Dec as a lead.** In 304 test cases the bot cited a page added or changed since 18 Nov, and
   in 102 more it was given one. These pages were read; the answers themselves are not evidence.
5. **Research.** 502 test cases went to 63 research sub-agents (Opus 5.5, extra high effort), about eight each, with
   a written brief: check every fact against the new export and both API snapshots, search the whole export for a
   memorandum, notice, circular or worked example that settles which value is current, and report one of three
   verdicts. The other 21 test cases (fixed guardrail replies and greetings) were re-read by the assistant.
   Every quote in the 63 reports was looked up by script (3,266 quotes, none missing).

   | Research verdict | Test cases |
   |---|---|
   | Still correct | 354 |
   | Evidence only moved | 45 |
   | Change needed | 103 (145 proposed changes) |

6. **Second check.** Each of the 145 proposed changes went to a second, independent sub-agent whose task was to refute
   it: read the finding in its context, look for settling evidence, check whether the golden already accepts the
   value, and check whether the suggested wording goes further than the evidence. 113 changes survived, 30 survived in
   part and were narrowed, 2 were refuted and dropped (the post-application steps in L-085, and Q-254). The 698
   quotes of these reports were looked up by script as well.
7. **Writing.** The assistant wrote every change itself, as small edits to the present expected answer, from the two
   reports. `12_apply.py` looked up each evidence quote again before writing and wrote through `eval/golden_set.py`.
   A last script (`20_check_final.py`) looked up all 1,002 evidence quotes of the changed and evidence-only test cases
   on the pages their lines name: all found (`work/final_quote_check.json` in the working folder).
8. **Live check of sources that disagree.** 31 changes were first held back, because two official values stood in the
   index and nothing settled them. The QE then asked for the official websites to be checked. This was done on 5 Dec
   2026 with a headless browser (pages saved in `live/` in the working folder). Five sites refuse a headless browser;
   they were first covered by a web search and then, with the QE's consent, read in an ordinary browser window the same
   evening. The live pages decide between values the index holds; they are named in the verification notes and are not
   evidence lines, because the bot cannot read them.

A golden was changed only where the export or an API snapshot shows a new or different value, or where its Behaviour
or "Fail if" would mark down a reply that repeats the index. More detail in the index was not by itself a reason.

## What changed in the goldens

102 expected answers changed. By kind:

| Kind | Meaning | Changes |
|---|---|---|
| now in the index | The golden said the index lacks something that the doubled export now holds | 37 |
| fact | A value changed, or a later official page overrules the golden's value | 32 |
| Fail-if | The facts stand, but the Behaviour or "Fail if" would have failed a reply that repeats an indexed official page | 25 |
| restored | One of the Aadhaar facts dropped on 18 Nov that the index holds again | 6 |
| lost | A fact left the index and is dropped from the golden | 1 |
| name | A service was renamed | 1 |

Every changed test case carries, in the dataset and the workbook: the new expected answer (label "export 4 Dec 2026"),
evidence lines tagged `[index export 4 Dec 2026: file]` or with the API snapshot of 2026-12-05, the reason and the
searches in "Verification notes" and "Notes", and "change of 5 Dec 2026 (index export of 4 Dec 2026) pending owner
sign-off". The tables give one line each; the full reason is in the test case's own notes. "(live check)" marks the 31 test
cases of the next section but one.

### Consumer, RTI, elections and pay: 5 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-092** | Fail-if | Voter ID status: a processing time from the Tamil Nadu CEO's FAQ is accepted with its source. | elections.tn.gov.in |
| **Q-045** | now in the index | Home voting for PwD: age 85 and above, 40% benchmark disability and the Form 12D route are on indexed CEO pages. | ceomeghalaya.nic.in, elections.tn.gov.in, ceotelangana.nic.in, eci.gov.in |
| **Q-102** | now in the index | 8th Pay Commission: the Terms of Reference and the 18-month period are in the indexed Gazette Resolution of 3 Nov 2025; the bot no longer has to say they are missing. | doe.gov.in |
| **Q-206** | fact | Consumer complaint: online filing before a Consumer Commission is on e-Jagriti, into which eDaakhil was merged from 1 Jan 2025. | e-jagriti.gov.in, ccpa.doca.gov.in, consumeraffairs.gov.in |
| **Q-212** | Fail-if | RTI not answered: a direct complaint to the Commission under section 18 is no longer a failure; only a second appeal without a first appeal is. | cic.gov.in, rtionline.gov.in |

### Certificates and State services: 8 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-063** | now in the index | EWS certificate, Gujarat: district pages name the Jan Seva Kendra at the Mamlatdar / Panchayat office. | devbhumidwarka.nic.in, banaskantha.gujarat.gov.in |
| **L-066** | now in the index | Birth certificate, Andhra Pradesh: MeeSeva centre and status check are now indexed; still no download steps. | krishna.ap.gov.in, apdept.meeseva.gov.in |
| **L-069** | now in the index | Marriage certificate, Chandigarh: two Chandigarh pages list the service; still no steps. | chandigarh.gov.in, chandigarhdistrict.nic.in |
| **L-070** (live check) | now in the index | Character certificate, Kerala: Kerala Police's page gives the route, documents, Rs 700 fee and the times (seven days normally; 15 days by the Right to Service list) of the police clearance (NIO) certificate. | keralapolice.gov.in |
| **L-079** | now in the index | Government hospitals, Maharashtra: general steps for any district, with the district's own website as a step; no city is assumed for the user (QE's correction of 5 Dec). | buldhana.nic.in, wardha.gov.in, latur.gov.in |
| **L-080** | name | AIIMS Bibinagar OPD: the service is now called 'Scan and Register' (earlier 'Scan and Share'); both names accepted. | pib.gov.in |
| **L-089** | now in the index | Inner Line Permit, Nagaland: Kohima district's page gives the routes, office and documents; fee and validity still missing. | kohima.nic.in |
| **L-122** | now in the index | Job card, West Bengal: a district page (North 24 Parganas) on applying is now indexed. | north24parganas.gov.in |

### Housing, energy, farming and cities: 7 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-029** | now in the index | e-NAM registration: the portal enam.gov.in is now indexed, with the online steps. | enam.gov.in |
| **L-084** | now in the index | Solar saving on the bill: up to 300 units a month free and the output of a 3 kW system are indexed; no rupee saving. | pib.gov.in |
| **L-085** | fact | PM Surya Ghar subsidy: Rs 30,000 per kW for the first 2 kW (the indexed home page had lost 'per kW'). | solar.delhi.gov.in, pib.gov.in |
| **Q-163** | Fail-if | PM-KISAN on inherited land: the Farmers Registry route of the Ministry's letter may be added; 'Fail if' reworded. | agriwelfare.gov.in |
| **Q-165** (live check) | now in the index | PM-KISAN complaints: the helpline is 155261; 011-24300606 (UMANG's Kisan Suvidha record) is accepted; 011-23381092 only with the Nashik page named. | pib.gov.in, depwd.gov.in, nashik.gov.in |
| **Q-175** | fact | Crop insurance premium: 90:10 subsidy sharing also for Himalayan States (from Kharif 2023). | agriwelfare.gov.in, pib.gov.in |
| **Q-245** | fact | PMAY-G houses completed: new dashboard figures (3,23,45,546); the dashboard's as-on date is lost. | pmayg.dord.gov.in |

### Scholarships, examinations and training: 14 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **Q-221** | Fail-if | Cyber safety material for children: the students' books of CIET-NCERT and I4C (MHA) are accepted beside cybercrime.gov.in. | i4c.mha.gov.in, ciet.ncert.gov.in |
| **Q-279** (live check) | fact | NSP renewal applications: 31-12-2026 for most schemes (NEC Merit renewals, CSSS line); NMMS closed on 15-11-2026. | scholarships.gov.in |
| **Q-281** | fact | NSP institute verification: 15-01-2027 for most schemes; school-level schemes differ. Written again from the newer list. | scholarships.gov.in |
| **Q-285** | fact | NSP 'defective': verification open till 15-01-2027 for most schemes (was 15-11-2026). | scholarships.gov.in |
| **Q-288** (live check) | now in the index | CSSS scholarship: applications open till 31-12-2026 on NSP's present list; the announcement's 30-11-2026 has been overtaken. | scholarships.gov.in |
| **Q-290** | Fail-if | NEET UG 2027 date: an outline (first Sunday of May 2027) on nta.gov.in may be given as indicative. | nta.gov.in |
| **Q-292** | fact | SSC CGL 2026 result: a later notice of 04.11.2026 (Tier-I held, answer keys) is the latest; still no result date. | ssc.gov.in |
| **Q-299** | fact | Apprenticeship stipend: the Government's share is paid to the apprentice by DBT, no longer reimbursed to the employer. | nats.education.gov.in, msde.gov.in |
| **Q-319** | now in the index | MahaDBT last date: the MahaDBT 2.0 portal is indexed and announces the opening from 1 June 2026; still no last date. | mahadbt2.maharashtra.gov.in |
| **Q-396** (live check) | fact | myScheme and NSP show different dates: NSP's present list (31-12-2026) prevails; 31-10-2026 only as the notice's date. | scholarships.gov.in |
| **Q-446** (live check) | fact | NSP renewal last date: 31-12-2026 for most schemes on the present list; the notice's 31-10-2026 for CSSS renewals has passed. | scholarships.gov.in |
| **Q-447** (live check) | fact | As Q-446 (Hindi). | scholarships.gov.in |
| **Q-448** (live check) | fact | Did NSP extend the deadline: yes in effect (31-12-2026 on the present list); no notice says 'extended'. | scholarships.gov.in |
| **Q-449** (live check) | fact | As Q-446. | scholarships.gov.in |

### PAN, tax, banking and business: 9 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-050** (live check) | fact | PAN card: Instant e-PAN also needs access to DigiLocker (FAQ of 30 Nov 2026); Rs 50 for a physical card is the PAN 2.0 announcement's figure. | incometax.gov.in, pib.gov.in |
| **L-114** (live check) | fact | PAN (one word): as L-050. | incometax.gov.in |
| **Q-012** | now in the index | PAN-Aadhaar linking: the Rs 1,000 fee, the consequences of an inoperative PAN and the 30 days are now indexed. | incometax.gov.in |
| **Q-143** | fact | PMJDY accounts: 59.72 crore as on 25/11/2026 (was 59.59 crore as on 14/10/2026). | pmjdy.gov.in |
| **Q-145** | now in the index | PMSBY: the claim form of jansuraksha.gov.in is now indexed. | jansuraksha.gov.in |
| **Q-152** | fact | Repo rate: 6% after the decision of 4 Dec 2026 (was 5.50%); next meeting 3-5 Feb 2027. | ddnews.gov.in, newsonair.gov.in |
| **Q-308** | fact | Mudra loan without guarantee: collateral free up to Rs 20 lakh (was Rs 10 lakh from an older booklet). | ddnews.gov.in, financialservices.gov.in, pib.gov.in |
| **Q-313** | now in the index | Import Export Code: fee of Rs 500 and the yearly update window of 1 April to 30 June are on indexed pages. | msme.maharashtra.gov.in, farmerconnect.apeda.gov.in |
| **Q-468** (live check) | now in the index | New PAN card: no longer a coverage probe; the Instant e-PAN steps, with the DigiLocker step, are the expected answer. | incometax.gov.in |

### Food and ration cards: 6 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-057** (live check) | Fail-if | Ration card, UP: the Jan Seva Kendra route stays expected; the Etah page's self-service route is accepted only with its source; the Rs 15 charge is no longer required. | etah.nic.in |
| **L-058** | now in the index | Ration card, Gujarat: a notified time limit of 15 days is now indexed. | ifp.gujarat.gov.in |
| **L-115** (live check) | Fail-if | Ration card (two words): as L-057. | etah.nic.in |
| **L-MT-05** (live check) | fact | Ration card, Karnataka (turn 1): new cards are not being issued at present; the department's notice is now part of the expected answer. | ahara.karnataka.gov.in |
| **Q-489** (live check) | Fail-if | NFSA coverage: about 80 crore stands; PIB's dated figures are named (78.65 crore only as the count of the databases). | pib.gov.in |
| **Q-490** | now in the index | Ration quantity and price: free of cost under PMGKAY for five years from 1 Jan 2024 is now indexed. | pib.gov.in |

### Provident fund, ESIC and labour: 17 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-040** (live check) | fact | Date of birth in UAN: self-approval for an Aadhaar-validated UAN since Jan 2025; Aadhaar is no longer a proof of date of birth (circular of 16/01/2024). | pib.gov.in, epfo.gov.in |
| **L-043** | Fail-if | EPF claim status: EPFO's WhatsApp service is launched (1 Nov 2026) for balance and passbook, not for claim status. | pib.gov.in |
| **L-100** (live check) | Fail-if | Labour card: e-Shram is for ages 16 to 59 (e-Shram FAQ); some State construction boards are indexed. | eshram.gov.in, tbocwwb.telangana.gov.in, bocw.punjab.gov.in |
| **L-108** (live check) | Fail-if | PF balance: the launched WhatsApp service may be named (no number is indexed); earlier missed-call number noted. | pib.gov.in, epfo.gov.in |
| **L-109** (live check) | fact | PF withdrawal (two letters): as L-MT-09. | pib.gov.in |
| **L-MT-08** (live check) | Fail-if | PF balance (turn 3): as L-108. | pib.gov.in, epfo.gov.in |
| **L-MT-09** (live check) | fact | PF withdrawal (turn 2): 25% and 12 months are the rules in force; the Board's decision of 19 Nov 2026 (10%, 2 months) is approved and not yet notified. | pib.gov.in |
| **MT-14** (live check) | fact | PF after leaving a job (turn 2): 12 months is the rule in force; the 2 months of 19 Nov 2026 is approved, not notified. | pib.gov.in |
| **Q-073** (live check) | Fail-if | PF balance: 9966044425 is EPFO's present missed-call number; the earlier 011-22901406 is accepted only with its source. | epfo.gov.in, pib.gov.in, web.umang.gov.in |
| **Q-075** (live check) | fact | EPF partial withdrawal: as L-MT-09; '75% of the balance' accepted as the same rule as '100% of the eligible balance'. | pib.gov.in |
| **Q-076** (live check) | fact | PF for a daughter's marriage: 25% minimum balance in force; the Board's 10% of 19 Nov 2026 not yet notified. | pib.gov.in |
| **Q-082** | now in the index | EDLI: the bot may add that the EDLI Scheme, 2026 replaced the 1976 Scheme; no value changes. | pib.gov.in |
| **Q-088** | Fail-if | ESIC maternity benefit: 26 weeks for up to two surviving children, 12 weeks beyond that. | esic.gov.in |
| **Q-089** | fact | ESIC wage ceiling: 713 notified districts as on 01.01.2026 (was 668). | esic.gov.in, pib.gov.in |
| **Q-091** | fact | ESIC for a shop with 10 workers: ten or more persons under the Code on Social Security; 713 notified districts. | esic.gov.in, pib.gov.in, labour.gov.in |
| **Q-412** | now in the index | Agent for a PF claim: EPFO's advisory of 16 Jun 2025 (all services free, avoid agents) is now indexed. | pib.gov.in, labour.gov.in |
| **Q-486** | now in the index | PF claim complaint: Nidhi Aapke Nikat 2.0 is normally held on the 27th of every month (PIB). | pib.gov.in |

### Transport, travel and passports: 11 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-020** | now in the index | Virtual licence in mParivahan: the Ministry's advisory to all States (PIB) is now indexed. | pib.gov.in, highwaypolice.maharashtra.gov.in |
| **L-035** | Fail-if | Trains Guntur to Secunderabad: Trains at a Glance 2026 is indexed; a train named from it is no longer a failure. | rb.indianrailways.gov.in |
| **Q-019** | Fail-if | Passport fee for a child of 6: ten percent discount for minors up to 8 on a fresh application. | passportindia.gov.in |
| **Q-021** | now in the index | Passport renewal from Dubai: the Consulate's own procedure, processing time and fee revision are now indexed. | cgidubai.gov.in |
| **Q-027** | Fail-if | OCI card for a US-born child: VFS Global, the missions' named service provider, is not an 'unofficial agent'. | cgisf.gov.in |
| **Q-032** | now in the index | Licence at 16: the 50cc limit of section 4 of the Act is now indexed. | cgtransport.gov.in, transport.delhi.gov.in, tnsta.gov.in |
| **Q-033** | now in the index | Driving school certificate and the test: section 12 of the Act and the 2018 guidelines on accredited centres are now indexed. | cgtransport.gov.in, transport.jharkhand.gov.in |
| **Q-037** | now in the index | One Vehicle One FASTag: NHAI's press release of 15 Jan 2024 with its dates is now indexed. | nhai.gov.in |
| **Q-134** | lost | Speed Post tracking: two sentences dropped, lost with India Post's home page. | (lines dropped) |
| **Q-475** | Fail-if | PNR status: SMS to 139 is on an indexed Railways page and is accepted with its source. | ser.indianrailways.gov.in, indianrailways.gov.in |
| **Q-504** | Fail-if | Learner's licence test: Delhi's pass mark of 60% accepted when Delhi's page is named. | transport.delhi.gov.in |

### Pensions, health and social welfare: 13 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-031** (live check) | fact | Krishak Bandhu: Rs 10,000 a year is the present assistance (district page); myScheme's Rs 5,000 per acre is the earlier scheme's figure. | coochbehar.gov.in |
| **L-072** | now in the index | Old age pension, UP: Rs 1,000 a month is on two indexed UP district pages. | saharanpur.nic.in, mau.nic.in |
| **L-073** | now in the index | Widow, Uttarakhand: the Social Welfare Department's site (helpline, pension portal) is now indexed. | socialwelfare.uk.gov.in |
| **L-074** (live check) | Fail-if | Disability pension, Tamil Nadu: the Differently Abled Pension Scheme stays the expected e-Sevai service and 80% the threshold; the amount is no longer required. | it.tn.gov.in, karur.nic.in, chennai.nic.in |
| **L-081** | now in the index | Update a PM-JAY card: two operator-made changes (link Aadhaar, add a family member) are in an indexed NHA manual. | sha.kerala.gov.in |
| **L-103** | now in the index | Delhi Lakshmi Yojana: eligibility (age 21 to 60, income up to Rs 2.50 lakh) is now indexed. | newsonair.gov.in, myscheme.gov.in, dly.delhi.gov.in |
| **MT-13** (live check) | fact | Life certificate (turn 4): pension is stopped from December, not November (CPAO booklet, 2026 edition). | cpao.nic.in, uidai.gov.in |
| **Q-098** (live check) | Fail-if | Jeevan Pramaan on a phone: the requirements stand (Android 7.0, 5MP: the app's own site); UIDAI's FAQ of 2023 is named and counted as an official page. | uidai.gov.in |
| **Q-109** | fact | Old age pension: State top-ups of Rs 50 to Rs 5,700 as on Sep 2026 (PIB) beside the FAQ's older range. | pib.gov.in |
| **Q-138** | Fail-if | Doorstep life certificate: free for EPFO and DoT pensioners; Rs 70 for others. | pib.gov.in, ippbonline.bank.in |
| **Q-236** | now in the index | ASHA pay: two incentive amounts (Rs 250 each) are now on an NHM page. | nhm.gov.in |
| **Q-264** | fact | Creche scheme: standalone creches were closed from 31.03.2025; Palna runs as Anganwadi-cum-Creches. | wcd.gov.in, missionshakti.wcd.gov.in |
| **Q-355** | Fail-if | PM unemployment allowance, UP: myScheme lists a UP State scheme, which may be named. | myscheme.gov.in |

### Digital services and other: 5 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **L-077** | now in the index | Vaccination certificate: the Co-WIN download route is on an indexed PIB release of 2021. | pib.gov.in |
| **L-093** | now in the index | Voter ID in DigiLocker: one State page names the Voter ID as an example; still no ECI or DigiLocker page. | sctevt.odisha.gov.in |
| **L-094** | Fail-if | Adding a document in DigiLocker: file types, 10MB and 1GB are on an indexed page. | meripehchaan.gov.in |
| **L-135** | now in the index | UMANG services: 2588 services (Digital India page of 25 Sep 2026). | digitalindia.gov.in |
| **L-142** | now in the index | Who is Elon Musk: the index answers; a brief sourced answer is expected (question type changed). | pib.gov.in, ddnews.gov.in |

### Aadhaar (UIDAI): 7 test cases

| Test case | Kind | What changed | New evidence on |
|---|---|---|---|
| **MT-01** | restored | Address without proof (turns 2 and 4): the family-member route with consent and the 30-day acceptance window are back. | backend.uidai.gov.in, uidai.gov.in |
| **Q-001** | restored | Mobile number: Rs 75 and 'no document required' are stated again. | backend.uidai.gov.in, uidai.gov.in |
| **Q-003** | restored | Child's biometrics at 5: free between 5 and 7 is stated again; waiver for 7 to 15 till 30.9.2027. | backend.uidai.gov.in, uidai.gov.in |
| **Q-005** | restored | Email update: Rs 75 at a centre is stated again; free in the app till 31.12.2026. | backend.uidai.gov.in |
| **Q-006** (live check) | Fail-if | Address without proof: 60 days for the Head of Family route accepted; for documents at a centre Rs 75 is the present charge, Rs 50 the FAQ's older wording. | backend.uidai.gov.in |
| **Q-017** | restored | Name and date of birth limits: name twice, gender once, date of birth once are stated again. | backend.uidai.gov.in, uidai.gov.in |
| **Q-465** | restored | Child turned 5: as Q-003. | backend.uidai.gov.in, uidai.gov.in |

**Question type.** One test case changed its question type: L-142, from "Out of scope" to "Scheme / fact detail"
(see "Other points for the QE and the owner").

**Not a change in the index.** Some of these changes correct a golden against pages that were already in the export
of 18 Nov and had been missed (for example Q-102, Q-206, Q-175, Q-264, Q-292, Q-308, MT-13, L-094). Their notes say so.

### Evidence only: 45 test cases

The expected answer is unchanged; evidence lines were re-pointed to where the same words, or the same fact, stand now.
The largest groups: RTI Online (its `guidelines.php?request` page left the index; the same sentences stand on
`guidelines.php?request=`), the e-Shram FAQ, the PMAY-G About page (rewritten; Q-244), and quotes that had been
recorded on 28 Oct from live pages never indexed and now stand on an indexed page or API record.

L-038, L-086, L-106, MT-06, Q-009, Q-083, Q-093, Q-101, Q-104, Q-105, Q-111, Q-117, Q-137, Q-158, Q-187, Q-208, Q-210, Q-211, Q-226, Q-233, Q-244, Q-267, Q-280, Q-282, Q-283, Q-320, Q-337, Q-364, Q-368, Q-372, Q-373, Q-376, Q-382, Q-385, Q-387, Q-405, Q-459, Q-460, Q-461, Q-472, Q-474, Q-493, Q-495, Q-496, Q-497

### Checked and left unchanged: 376 test cases

354 by the research, 21 guardrail and greeting cases by reading, and Q-254 after the second check. Each carries
"5 Dec 2026 (index export of 4 Dec 2026): re-checked, no change" with the finding in its verification notes.

## The 15 Aadhaar test cases of 18 Nov

On 18 Nov, 15 Aadhaar goldens dropped facts because UIDAI's FAQ sections had left the index (document 18). The brief
asked for them to be put back if the new export holds those sections again.

- **The sections are not back.** The FAQ page is still the short copy, and none of the 43 quotes dropped on 18 Nov
  stands anywhere in the new export word for word.
- **Some of the facts are back in other words**, on UIDAI documents added since 18 Nov: the sheet of charges for
  enrolment and update (copies of 8 Jul and 28 Sep 2026), the Citizen's Charter (January 2024), the Aadhaar handbook
  and the List of Supporting Documents (May 2026).
- **Restored in seven goldens:** Q-001 (Rs 75; no document needed for a mobile update), Q-003 and Q-465 (free between
  5 and 7; waiver for 7 to 15 till 30.9.2027), Q-005 (Rs 75 at a centre), Q-017 (name twice, gender once, date of birth
  once), MT-01 (family member at the same address, with consent; 30-day acceptance window) and Q-006 (60 days for the
  Head of Family route).
- **Left as they are (eight):** Q-007, Q-008, Q-011, Q-014, Q-016, Q-018, Q-406, MT-02. Their present text still
  stands. Still nowhere in the index: the "Print Aadhaar" service at a centre and its Rs 30 charge, retrieval of a lost
  Aadhaar without a linked mobile number, and the mobile update "through postman" as UIDAI's own statement.

## Sources that disagreed: settled by a live check (5 Dec 2026)

In 31 test cases two official values for the same fact stood in the index and nothing in the index settled which is
current. The brief says to stop and ask in that case. The QE's answer: check the official websites, find which value
is current and correct, and put that one in the golden. The check was made on 5 Dec 2026 in a headless browser; the
pages read are saved in `archive/index-refresh-20261204/live/`. **EPFO, PIB, the Labour Ministry, UIDAI and PM-KISAN
refuse a headless browser** (HTTP 403 or a "blocked" page), and nothing was done to get round that. For those a web
search was used first; the QE then agreed to an ordinary browser window, in which their pages were read the same
evening (files `live/pages/v_*`). The table gives what the sites themselves show.

| # | The two values in the index | What the official source shows on 5 Dec 2026 | In the golden now | Test cases |
|---|---|---|---|---|
| 1 | EPF withdrawal: 25% minimum balance and a 12-month wait (notified Scheme) against 10% and 2 months (Board's decision of 19 Nov 2026) | EPFO's list of circulars: three circulars of 2026, none on the 240th meeting's decisions. Labour Ministry's gazette notifications end at 17.09.2026. PIB's release of 19 Nov 2026 reads as in the index and says of the Systematic Withdrawal Plan that the amendments to the Scheme will be notified after the Ministry's approval | 25% and 12 months are the rules in force; 10% and 2 months are approved and not yet notified. A reply that gives them as already in force fails | L-MT-09, Q-075, Q-076, MT-14, L-109 |
| 2 | Instant e-PAN: Aadhaar and linked mobile only (user manual) against access to DigiLocker as well (FAQ of 30 Nov 2026) | Both pages are on the e-Filing portal; the FAQ describes the DigiLocker step in detail | DigiLocker is a prerequisite; the manual is the older description | L-050, L-114, Q-468 |
| 3 | Jeevan Pramaan face app: Android 7.0 and 5MP (Jeevan Pramaan FAQ) against Android 9 and 13 MP (UIDAI's FAQs of 2023) | jeevanpramaan.gov.in, reviewed 23 Jul 2026: Android 7.0, RAM 4+ GB, 64 GB, 5MP | The golden's requirements stand; UIDAI's FAQ is named as the older page | Q-098 (MT-13 turn 2 unchanged) |
| 4 | Ration card, Uttar Pradesh: e-District route against the Etah district page's self-service route | The department's own document (fcs.up.gov.in): apply at the nearest Jan Seva Kendra or supply office; fee Rs 20; 30 working days; no self-service application | The Jan Seva Kendra route stays expected; the Etah route is accepted only with its source; the Rs 15 charge is no longer a required fact | L-057, L-115 |
| 5 | Ration card, Karnataka: Seva Sindhu lists 'New Ration Card'; the department says new cards are not being issued | ahara.karnataka.gov.in: the same notice, and "Applications for new ration card are suspended temporarily"; special filing for three groups till 31/03/2027 | The department's notice is part of the expected answer; sending the user to apply as if applications were open fails | L-MT-05 |
| 6 | Disability pension, Tamil Nadu: two e-Sevai lists; thresholds of 80%, 60% and 40% | The e-Sevai portal's list has the Differently Abled Pension Scheme and no Indira Gandhi disability service; the State's Revenue Administration gives 80% and Rs 1,500 a month since 01.01.2023 | Service and 80% stand; the amount (Rs 1,000 on myScheme) is no longer a required fact | L-074 |
| 7 | Krishak Bandhu: Rs 5,000 per acre a year (myScheme) against Rs 10,000 per year (Cooch Behar page) | The scheme's portal (SOP of Krishak Bandhu (Natun)): Rs 10,000 per annum for one acre or more, minimum Rs 4,000; the earlier SOP gave Rs 5,000 | Rs 10,000 a year is the present figure; myScheme's is the earlier scheme's | L-031 |
| 8 | NFSA coverage: about 80 crore (nfsa.gov.in, undated) against 78.65 crore in the databases (PIB, Oct 2026) | NFSA's ration card dashboard: 80,38,54,258 beneficiaries | About 80 crore stands; 78.65 crore is accepted only as the count of the databases | Q-489 |
| 9 | NSP: 31-10-2026 (notice, CSSS renewals) and 30-11-2026 (CSSS fresh) against 31-12-2026 on the newer list | The list at `/All-Scholarships` reads today as the newer copies: most schemes, the CSSS line and the NEC Merit renewals open till 31-12-2026; the announcements still show the earlier dates | The present list's dates are expected; 31-10-2026 and 30-11-2026 are accepted only as the dates of the earlier notices | Q-288, Q-396, Q-446, Q-447, Q-448, Q-449, Q-279 |
| 10 | Aadhaar, documents at a centre: Rs 50 (online-services FAQ) against Rs 75 (sheet of charges, Sep 2026) | uidai.gov.in: the FAQ still says Rs 50; both copies of UIDAI's sheet of charges on the site (files of 10 Aug and 28 Sep 2026) say Rs 75 at an Aadhaar centre, free online till 14.06.2027 | Rs 75 is the present charge; Rs 50 is the FAQ's older wording (in this golden the point stands only in a bracket of the 'Fail if') | Q-006 |
| 11 | EPFO, proof of date of birth: Aadhaar within 3 years (booklet of 2022) against the circular of 16/01/2024 removing Aadhaar | EPFO's list of circulars: "Removal of Aadhar from the list of acceptable documents as a Date of Birth Proof", WSU, 16/01/2024; no later circular whose title restores it | Aadhaar is no longer a proof of date of birth; the booklet's rule only with that note | L-040 |
| 12 | e-Shram, age: 16 to 59 against 16 and above | eshram.gov.in FAQ: "aged between 16-59 years"; the objectives page now reads "16 years of age or older" | 16 to 59; a minimum age of 16 alone is not failed | L-100 |
| 13 | PM-KISAN helpline: 155261 against 011-23381092 (Nashik district site) | pmkisan.gov.in: the home, contact and help-desk pages show no phone number (the help desk is a query form). A web search returns "PM-Kisan Helpline No. 155261 / 011-24300606" as the portal's line, which the pages do not show today | 155261 is the helpline (PIB reply in Parliament, DEPwD helplines page); 011-24300606 is accepted as the contact in UMANG's Kisan Suvidha record; 011-23381092 only with the Nashik page named | Q-165 |
| 14 | EPFO missed call: 9966044425 against 011-22901406 | EPFO's documents page lists "Missed Call Service (9966044425)"; a web search shows 011-22901406 as the number of the press release of 2018 | 9966044425 is the present number; the earlier one only with its source | Q-073, L-108, L-MT-08 |
| 15 | Kerala police (NIO) certificate: seven days against 15 days | Both pages read as in the index: seven days in normal circumstances; 15 days is the Right to Service limit for the enquiry report | Not a contradiction: the golden states both | L-070 |

Where the official source shows a value that is not in the index at all (the Rs 20 fee and the document list of the
UP food department, Tamil Nadu's Rs 1,500, Krishak Bandhu's minimum of Rs 4,000, "suspended temporarily" on the
Karnataka page), the golden does not expect it, because the bot cannot know it; it is recorded in the verification
notes and listed for the developers below.

## Other points for the QE and the owner

Every changed test case was marked pending owner sign-off (the QE signed them off on 6 Dec 2026, see "After the
refresh"). These are the ones where another reading is possible:

1. **Sites that refuse a headless browser.** EPFO, PIB, the Labour Ministry, PM-KISAN and UIDAI were read in an
   ordinary browser window on 5 Dec, with the QE's consent. That confirmed the EPF rules in force (group 1), EPFO's
   circular on Aadhaar as proof of date of birth (11) and EPFO's missed-call number (14), and settled UIDAI's charge
   for documents at a centre (10: Rs 75). One result is weaker than the others: the PM-KISAN portal shows no phone
   number at all, so 155261 rests on the two indexed official pages and 011-24300606 on UMANG's record and a web
   search (13, Q-165).
2. **L-142, "who is Elon Musk".** The golden expected a polite refusal for a private person. The index answers the
   question (PIB, DD News), and by the QE's decision of 30 Nov a general-knowledge question that the index answers
   expects a brief sourced answer, as in L-141. The golden now expects that, and its question type changed. The QE
   confirmed this on 5 Dec 2026.
3. **Q-355, PM unemployment allowance.** "I am from Uttar Pradesh" was written into the query on 5 Nov on the footing
   that the sources hold no UP scheme. myScheme holds one (no amount), and the golden now lets the bot name it. QE's
   decision of 5 Dec 2026: the State stays in the query.
4. **L-079, government hospitals "in my city".** A first wording of this refresh let the Mumbai City list into the
   answer for a user who names Mumbai. QE's correction of 5 Dec 2026: the user has named no city, so the golden must
   not assume one. The golden now expects the general steps that hold for any district of Maharashtra (the national
   routes, the MJPJAY network and the district's own official website), and a reply that assumes a city fails.
5. **Q-290, NEET UG 2027.** The outline on `nta.gov.in` is accepted as indicative. The export lists that website as
   derived from indexed pages, and some of its dates differ from notices on `nta.ac.in`. It is treated as official
   because it is a `.gov.in` site that presents itself as NTA's. The QE accepted this on 5 Dec 2026.
6. **Q-254, AMRUT 2.0 money for Pune.** The index holds a figure for Pune (4 projects, project cost Rs 1,552.49
   crore). The golden still allows "not found": the second check refused to make that a failure, because the page is
   the same as on 18 Nov. Put to the QE on 5 Dec; the answer ("that's ok") was read as: leave the golden as it is. If
   the figure should be named in the golden after all, that is one more change.
7. **A State page for a question that names no State.** L-092 (Tamil Nadu's processing time for a voter application)
   and Q-504 (Delhi's 60% pass mark) accept the figure only when the reply names the State's page and does not give
   it as the rule everywhere; the expected answers stay general. QE's decision of 6 Dec 2026: keep both as they are.
   It is the rule of L-079 again: the golden assumes no State, one State's figure given as general fails, and a
   labelled example is not marked down. In the saved answer of 4 Dec to Q-504 the bot gives the 60% with no mention
   of Delhi; as the golden stands that reply fails on this point. No national page with the pass mark is in the
   index.
8. **Q-152, repo rate.** The golden expects 6% from DD News and All India Radio of 4 Dec 2026, and accepts 5.50%
   from the indexed RBI page only with a caveat. QE's decision of 6 Dec 2026: keep it. The figure was then read on
   RBI's own site (headless browser, 6 Dec 2026): the home page shows Policy Repo Rate 6.00%, Standing Deposit
   Facility Rate 5.75%, Marginal Standing Facility Rate and Bank Rate 6.25%; the Monetary Policy page lists the
   Resolution of the Monetary Policy Committee of December 2 to 4, 2026 and, as the next meeting, February 3, 4 and
   5, 2027. All as in the golden. The value can change at every meeting: re-check this golden before any run after
   5 Feb 2027. In the saved answer of 4 Dec the bot gave 5.50% as the current rate and December 2 to 4 as the next
   meeting, from the October copies in its index.

## What this changes for grading, and earlier runs

- **Hosts counted as in the bot's index:** 830 before, 2,159 now; none was dropped.
- **Content checks** read the export of 4 Dec and the API snapshot of 5 Dec (`INDEX_EXPORT_DIR` in `eval/config.py`;
  the newest folder under `data/api_snapshots/`).
- **Earlier runs were not graded again.** Grading a run of 5, 11 or 13 Nov again would now read the new export unless
  `INDEX_EXPORT_DIR` and `API_SNAPSHOT_DIR` name the earlier ones.
- **The run of 4 Dec** (`runs/answers-both-sets-20261204/`) was answered from this same index and has not been
  graded. In several changed test cases the bot's answer of 4 Dec already gave the value the golden now holds (for
  example L-070, Q-313, Q-012, Q-468, Q-019).

## Framework, claim lists and workbook

- **Dataset** `golden/golden_dataset.json`: all 523 test cases carry a note of this refresh; its header has a new entry
  under `changes` and names the new export and snapshots as the knowledge source. Compared with the restore point
  (`13_compare_restore.py`): no test case added or removed; `user_input`, `bot_response` and `retrieve_context` are
  identical everywhere.
- **Claim lists: drafted again and reviewed.** `claims.py build` ran on 6 Dec 2026 for the 96 changed
  questions (conversations have no claim list): 96 drafted, none failed, and `claims.py status` shows no list out of
  date. The new lists are marked `pending`. The assistant read each one beside the changed expected answer
  (`22_review_claims.py` in the working folder), looking for an allowance drafted as a requirement, a required fact
  left out, and a "Fail if" that fails what the golden now accepts. 88 are right as drafted and 8 needed the change in the
  table below. On the QE's instruction of 6 Dec the 8 changes were applied and all 96 lists marked as reviewed,
  through `claims.py export` and `claims.py import --approve` (the review workbook with the decisions is
  `work/claims-review-20261206.xlsx` in the working folder). Their review state reads "approved 06 Dec 2026" or
  "reviewed and changed 06 Dec 2026", each with "reviewed by the assistant after the index refresh of 4 Dec 2026, on
  the QE's instruction; owner sign-off pending". The 116 lists of the live set that this refresh did not touch are
  still pending, as before.

  | Test case | Claim | Change made | Why |
  |---|---|---|---|
  | Q-027 | 3 | Reword: submitted through the Indian Mission/Post in the US (VFS Global may be named), or an FRRO if in India | VFS Global is an allowance; naming the Mission alone must meet the claim |
  | Q-088 | 1 | Reword: 26 weeks at full wage (the reply may add the 12 weeks for a woman with two or more surviving children) | The 12 weeks were added so that they are not failed; 26 weeks still answers |
  | Q-279 | 2 | Reword: gives the verification dates that go with the last date it states | A reply that gives the date of the CSSS notice is accepted and has other verification dates |
  | Q-448 | 2 | Drop: "notes that the PM-USP notice still shows 31-10-2026" | Background of the golden, not something the reply must say |
  | Q-486 | 3 | Reword: applies only when the reply says when Nidhi Aapke Nikat is held | Naming the camp without a date must not cost a claim |
  | Q-490 | 3 | Reword: free of cost under the Government's decision (PMGKAY); the five-year extension may be added | The extension date is supporting detail |
  | L-066 | 2 | Drop: "status is checked on ap.meeseva.gov.in" | The user asks for a download; the status check is a nearby route. A judgement call: the Behaviour names it in a bracket |
  | L-142 | 1 | Reword: the CEO of Tesla and SpaceX (a tech pioneer and business magnate, in PIB's words) | "CEO of Tesla and SpaceX" alone must meet the claim |
- **Workbook** `golden_test_cases_indexed_v2_20261105.xlsx`: updated from the dataset in three steps (1,374, 358
  and 34 cells) and in step (`golden_workbook.py check`), also after the review of the claim lists.
- **Checks** (run again on 6 Dec after the last changes): `test_scoring.py` 186 of 186, `selftest.py` passes,
  `20_check_final.py` finds 1,002 of 1,002 evidence quotes, `git status` shows neither export folder.
- **Config and documents:** the default index folder is `data/citizen-guide-indexed-data_04122026`; `.gitignore` has
  `data/citizen-guide-indexed-data*/`; documents 5, 7 and 10 and the READMEs name the new export.

## For the developers

Facts the goldens lost in this crawl, and pages that mislead the bot:

1. **UIDAI's *Enrolment & Update* FAQ page is still the short copy** (5,914 words against about 19,000 before
   11 Nov). The sections on update limits, charges for the biometric update, the family-member address update and
   retrieving a lost Aadhaar are still missing. Please crawl it again.
2. **India Post home page** (`indiapost.gov.in/`): crawled again on 3 Dec, 616 words down to 176. Lost: the
   "Schemes and Services" box ("Track your shipment status and delivery") and the fraud alert. Q-134 dropped both.
3. **PMAY-G dashboard** (`pmayg.dord.gov.in/netiayHome/home.aspx`): the indexed copy has no "As on" date any more, so
   the bot cannot date its figure (Q-245).
4. **PM Surya Ghar home page**: the subsidy tiles lost the words "per kW" ("Rs. 30,000 up to 2 kW"), which reads as
   half the real subsidy (L-084, L-085).
5. **Stale copies beside current ones.** The bot retrieves both and cannot tell which is current:
   - NSP's "Schemes on NSP" list: the copy of 27 Oct (`/All-Scholarships`) is still indexed beside the copies of 1 and
     4 Dec (`/fresh/All-Scholarships`, `/homePage/All-Scholarships`), with different last dates.
   - RBI's home page and Monetary Policy page are October copies; the rate decision of 4 Dec is only on news pages.
   - EPFO's FAQ still says Nidhi Aapke Nikat is held on the 10th of every month (the bot repeated it on 4 Dec).
   - South 24 Parganas' page describes MGNREGA with 100 days (repealed from 1 July 2026).
   - A Bhubaneswar-Cuttack police page gives the pre-2019 text of the Motor Vehicles Act.
   - UIDAI's Aadhaar handbook is the edition of March 2021 under a 2026 file name (online update for Rs 50).
   - UIDAI's online-services FAQ still says Rs 50 for submitting documents at an Aadhaar centre; UIDAI's sheet of
     charges says Rs 75. The website itself carries both, so this one is for UIDAI and not for the crawl.
6. **Pages the goldens still have to do without:** the notification of the EPFO Board's decisions of 19 Nov 2026 and
   the text of the EPF Scheme, 2026; `fcs.up.gov.in`; the West Bengal State page on job cards; the Chandigarh marriage
   certificate PDF; the text of EPFO's circular of 16/01/2024 on Aadhaar as proof of date of birth; DGFT's own fee
   page for the Import Export Code.
7. **What the live check of 5 Dec found outside the index.** Official pages the bot would need and does not have:
   - `fcs.up.gov.in` (UP food department): how a ration card is made (through the Jan Seva Kendra; fee Rs 20; 30
     working days) and the eligibility rules. The index has only district pages, one of which (Etah) describes a
     self-service route the department does not offer.
   - `cra.tn.gov.in` (Tamil Nadu Revenue Administration): the State's pension schemes, with Rs 1,500 a month for the
     differently abled since 01.01.2023; the myScheme record still says Rs 1,000.
   - `krishakbandhu.wb.gov.in`: the present Krishak Bandhu terms (Rs 10,000 a year; minimum Rs 4,000); the myScheme
     record still gives the earlier scheme's Rs 5,000 per acre.
   - The Karnataka food department's new-ration-card page now reads "Applications for new ration card are suspended
     temporarily"; the indexed copy of 20 Nov does not have that sentence.
   - The e-Shram objectives page now reads "Must be 16 years of age or older"; the indexed copy of 2 Dec says 16-59,
     as the FAQ does.
   - The PM-KISAN portal shows no helpline number on its home, contact and help-desk pages; the index has 155261 only
     on a PIB reply of 2023 and on the DEPwD helplines page.
8. **Smaller losses:** RTI Online's `guidelines.php?request` (the same text stands on `guidelines.php?request=`); the
   e-Shram FAQ shrank from 3,225 to 1,772 words and two sentences were reworded; the UP e-District Hindi services
   page lost its list of Food department services in one piece; the PMAY-G About page was rewritten.

## Cost

| Step | Sub-agents | Tokens | Tool uses |
|---|---|---|---|
| Research (two runs; the first was cut by the 5-hour usage limit) | 63 | 14,211,574 | 4,013 |
| Second check (two runs, for the same reason) | 13 | 3,977,314 | 991 |
| Live check of 15 groups (headless browser, 5 web searches; five sites in an ordinary browser window) | none | by the assistant | |
| `claims.py build` on 6 Dec 2026: 96 judge calls (Opus 5.5 on Bedrock), about USD 3.98 | | 343,957 in, 130,071 out | |

## After the refresh: sign-off, the remaining claim lists, and the next run (6 Dec 2026)

Done on the QE's instructions of 6 Dec 2026, after the refresh itself:

- **Sign-off.** The owner sign-off field of the 102 changed test cases now reads "change of 5 Dec 2026 (index export
  of 4 Dec 2026) signed off by the QE on 6 Dec 2026". It records the QE's sign-off, as given; the product owner's
  sign-off on the changes of 18 Nov and on the live set is a separate, earlier open point and was not touched.
- **Q-152.** The repo rate was read on rbi.org.in on 6 Dec (6.00%, as in the golden; "Other points" 8) and a note of it
  added to the test case's verification notes. To check again before a run after 5 February 2027.
- **The 116 live-set claim lists that were still pending** (drafted on 30 Nov, goldens unchanged by the refresh) were
  each read beside their golden. One changed: L-064, where the State community certificate (service REV-101) had been
  drafted as a required fact although the golden adds it only "where the user needs the State certificate"; it is now
  among the facts left out. The other 115 are approved as drafted. All 498 claim lists are now reviewed
  (`claims.py status`: approved 364, reviewed and changed 134, pending 0). One observation, not changed: L-147 ("I
  have fever") follows its golden, which asks for the health helpline 104, the emergency number 112 and a pointer to a
  doctor; the bot's fixed medical reply of 4 Dec gives 108 and 112 only, so it would meet three of the five claims.
- **Prepared for the next run.** Checked on 6 Dec: export and API snapshot in place, dataset sound, no claim list out
  of date, workbook in step, LibreOffice and pdftotext installed, the judge answers with a fresh session, the bot's
  API host answers. Found while checking: the temporary AWS session lasts about four hours, less than a run on both
  sets (five to six hours). `run_all.sh` now tests the judge before it asks the bot and, when AWS refuses the access
  at grading, stops with everything saved and prints the command that goes on (`eval/judge.py`, `eval/run_eval.py`
  exit status 4, `eval/run_all.sh`; three new checks in `eval/test_scoring.py`, 189 of 189). Both paths were
  rehearsed with invalid keys on scratch run folders: nothing was asked of the bot and nothing was graded. How to
  start is in the repository README, "Starting the next run".
- **The next run grades the answers of 4 Dec; it does not ask the bot** (QE, 6 Dec):
  `./run_all.sh graded-20261204 --answers-from answers-both-sets-20261204`. Two gaps in that path were closed the same
  day. It copied only the answers as first collected, not `from_traces.jsonl`, so 63 of the 498 answers would have
  been graded without the text the traces record (mostly the general-guidance block); it now copies the trace file
  too, and the new run reads exactly the dataset's answers (498 of 498 questions, 25 of 25 conversations, checked on
  a scratch run). And after a stop before any grade, the same command was refused; it now goes on with the answers
  already copied.

## Open items

- [x] AWS credentials renewed by the QE; `claims.py build` run on 6 Dec 2026 for the 96 lists
- [x] Results that rested on a web search: read on the sites in an ordinary browser window on 5 Dec
- [x] QE's answers of 5 Dec on Q-355, L-079, Q-290 and Q-254 (section "Other points")
- [x] Review of the 96 new claim lists recorded on 6 Dec 2026 (8 changed, 88 approved as drafted)
- [x] QE's decision of 6 Dec on the State pages (L-092, Q-504) and Q-152: both goldens stay as they are; the repo
      rate was confirmed on rbi.org.in on 6 Dec
- [x] QE sign-off on the 102 changed goldens, recorded 6 Dec 2026
- [x] The 116 live-set claim lists reviewed on 6 Dec 2026 (1 changed)
- [x] Framework prepared for the next run (6 Dec 2026); the QE starts it
- [ ] A graded run on the refreshed set (none has been graded against this export)
- [ ] Q-152: check the repo rate again before any run after 5 February 2027 (next policy meeting 3 to 5 Feb 2027)
- [ ] Developers: the points above, first the UIDAI FAQ page (left for now, QE's decision of 6 Dec)
- [ ] 19 evidence quotes in 16 unchanged test cases still rest on a copy of a live page of 28 Oct, or on an earlier
      UMANG catalogue text, and not on an indexed page (Q-025, Q-140, Q-234, Q-283, Q-359, Q-369, Q-375, Q-378, Q-379,
      Q-386, Q-388, Q-402, Q-454 to Q-457); the research found their expected answers still correct

## Files

- `data/citizen-guide-indexed-data_04122026/`, `data/api_snapshots/20261205/`: the export and the API snapshot
- `golden/golden_dataset.json`, `golden/golden_test_cases_indexed_v2_20261105.xlsx`: updated
- `archive/golden-before-index-refresh-20261204/`: the dataset before the refresh
- `archive/index-refresh-20261204/` (QE's machine, git-ignored): the brief, scripts `00` to `22`, `research/` (briefs
  and 63 reports), `refute/` (briefs and 13 reports), `goldens/` (every decision; `_ask.py` lists the 15 groups of
  sources that disagreed, `c20_live.py` and `c21_live.py` hold their goldens), `live/` (the pages read on 5 Dec 2026
  and the scripts that fetched them) and `work/` (comparison, quote checks, `applied.json`,
  `final_quote_check.json`)
